#!/usr/bin/env python3
"""AstroBot web server.

A dependency-light chat backend built on the Python standard library:

* Serves the static HTML/CSS/JavaScript UI in ``static/``.
* ``GET  /api/health`` -> ``{"ok": true, "gemini_configured": bool, "model": str}``
* ``POST /api/chat``   -> ``{"reply": str, "sources": [...], "weather": {...}?}``

The Gemini API key is read from the ``GEMINI_API_KEY`` / ``GOOGLE_API_KEY``
environment variables (or a local ``.env`` file) and never leaves the server.
Without a key the server still answers weather questions (wttr.in) and web
lookups (DuckDuckGo Instant Answers + Wikipedia), so the UI is fully
testable before you add a key.

Run it with::

    python Astrobot/web/server.py          # http://127.0.0.1:8000
    PORT=9000 python Astrobot/web/server.py
"""

from __future__ import annotations

import json
import os
import re
import sys
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

# ---------------------------------------------------------------------------
# Paths & configuration
# ---------------------------------------------------------------------------

WEB_DIR = Path(__file__).resolve().parent
STATIC_DIR = WEB_DIR / "static"
ASTROBOT_DIR = WEB_DIR.parent
REPO_ROOT = ASTROBOT_DIR.parent

DEFAULT_MODEL = "gemini-3.5-flash"
MAX_BODY_BYTES = 64 * 1024          # 64 KiB request-body cap
MAX_MESSAGE_CHARS = 4_000
MAX_HISTORY_ITEMS = 20
MAX_HISTORY_CHARS = 4_000
HTTP_TIMEOUT = 8                    # seconds, for weather / web lookups
USER_AGENT = "AstroBot/2.0 (+https://github.com/CodewithZaeem-creator/AstroBot-Ai-chatbot)"

SYSTEM_PROMPT = (
    "You are AstroBot, a friendly and helpful AI assistant. "
    "Answer clearly and concisely, using Markdown (headings, lists, code "
    "blocks) when it helps. If live context from the internet is provided "
    "below, base your answer on it and cite the sources by name. If the "
    "context does not answer the question, say so instead of guessing."
)

SETUP_REPLY = (
    "Hi! I'm AstroBot, but my Gemini brain isn't connected yet, so I can't "
    "chat properly right now.\n\n"
    "**To switch me on:**\n"
    "1. Get a free API key from [Google AI Studio](https://aistudio.google.com/apikey).\n"
    "2. Copy `.env.example` to `.env` in the project root and paste your key "
    "after `GEMINI_API_KEY=` (or set the `GEMINI_API_KEY` environment variable).\n"
    "3. Restart the server: `python Astrobot/web/server.py`\n\n"
    "In the meantime I can still help with things that don't need the key — "
    "try asking for the **weather in Stockholm**, or turn on **Web search** "
    "and ask me a factual question."
)


def parse_env_text(text: str) -> dict[str, str]:
    """Parse the simple ``KEY=value`` lines of a ``.env`` file."""
    values: dict[str, str] = {}
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        if line.startswith("export "):
            line = line[len("export "):].lstrip()
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key:
            values[key] = value
    return values


def load_dotenv(paths: list[Path] | None = None) -> None:
    """Load ``.env`` from the repo root / Astrobot dir into ``os.environ``.

    Real environment variables always win; missing files are fine.
    """
    if paths is None:
        paths = [REPO_ROOT / ".env", ASTROBOT_DIR / ".env"]
    for path in paths:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        for key, value in parse_env_text(text).items():
            os.environ.setdefault(key, value)


def get_api_key() -> str | None:
    """Return the configured Gemini key, or ``None`` if there isn't one."""
    for name in ("GEMINI_API_KEY", "GOOGLE_API_KEY"):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    return None


def get_model() -> str:
    return os.environ.get("GEMINI_MODEL", "").strip() or DEFAULT_MODEL


# ---------------------------------------------------------------------------
# Small HTTP helper (stdlib only, so the server runs with zero installs)
# ---------------------------------------------------------------------------

def http_get_json(url: str, timeout: int = HTTP_TIMEOUT):
    """GET ``url`` and decode the JSON body. Raises on network/HTTP errors."""
    request = urllib.request.Request(
        url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"}
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        charset = response.headers.get_content_charset() or "utf-8"
        return json.loads(response.read().decode(charset, errors="replace"))


# ---------------------------------------------------------------------------
# Weather (wttr.in, free, no key)
# ---------------------------------------------------------------------------

_CITY_STOPWORDS = {
    "today", "tomorrow", "tonight", "now", "please", "right", "currently",
    "this", "week", "weekend", "morning", "afternoon", "evening", "like",
    "outside", "there", "and", "or", "then",
}

_WEATHER_PATTERNS = [
    r"weather\s+(?:like\s+)?(?:in|for|at)\s+(.+)",
    r"temperature\s+(?:in|for|at)\s+(.+)",
    r"(?:hot|cold|warm|raining|snowing|sunny|cloudy)\s+(?:in|at)\s+(.+)",
    r"forecast\s+(?:in|for|at)\s+(.+)",
]


def extract_city(message: str) -> str | None:
    """Pull a (possibly multi-word) city name out of a weather question.

    >>> extract_city("What's the weather in New York?")
    'New York'
    >>> extract_city("weather in San Francisco today please")
    'San Francisco'
    """
    text = message.strip()
    for pattern in _WEATHER_PATTERNS:
        match = re.search(pattern, text, flags=re.IGNORECASE)
        if not match:
            continue
        candidate = match.group(1).strip(" \t?.!,;:")
        words: list[str] = []
        for word in candidate.split():
            clean = word.strip("?.!,;:")
            if not clean or clean.lower() in _CITY_STOPWORDS:
                break
            words.append(clean)
            if len(words) >= 4:  # city names are not sentences
                break
        if words:
            return " ".join(words)
    return None


def is_weather_question(message: str) -> bool:
    lowered = message.lower()
    return any(
        word in lowered
        for word in ("weather", "temperature", "forecast", "raining", "snowing")
    )


def fetch_weather(city: str) -> dict | None:
    """Fetch current weather for ``city`` from wttr.in. ``None`` on failure."""
    url = "https://wttr.in/{}?format=j1".format(urllib.parse.quote(city))
    try:
        data = http_get_json(url)
        current = data["current_condition"][0]
        area = (data.get("nearest_area") or [{}])[0]

        def area_field(name: str) -> str:
            values = area.get(name) or [{}]
            return str(values[0].get("value", "")).strip()

        place = area_field("areaName") or city
        region = area_field("region")
        country = area_field("country")
        location = ", ".join(p for p in (place, region, country) if p)
        return {
            "city": place,
            "location": location,
            "temp_c": current.get("temp_C"),
            "feels_like_c": current.get("FeelsLikeC"),
            "condition": (current.get("weatherDesc") or [{}])[0].get("value", "").strip(),
            "humidity": current.get("humidity"),
            "wind_kmph": current.get("windspeedKmph"),
            "wind_dir": current.get("winddir16Point", ""),
        }
    except Exception:
        return None


def format_weather(weather: dict) -> str:
    parts = [
        "Weather in **{}**: {}°C".format(weather["location"], weather["temp_c"])
    ]
    if weather.get("condition"):
        parts[0] += ", {}".format(weather["condition"].lower())
    parts[0] += "."
    details = []
    if weather.get("feels_like_c") not in (None, weather.get("temp_c")):
        details.append("feels like {}°C".format(weather["feels_like_c"]))
    if weather.get("humidity"):
        details.append("humidity {}%".format(weather["humidity"]))
    if weather.get("wind_kmph"):
        wind = "wind {} km/h".format(weather["wind_kmph"])
        if weather.get("wind_dir"):
            wind += " from the {}".format(weather["wind_dir"])
        details.append(wind)
    if details:
        parts.append("Right now it " + ", ".join(details) + ".")
    return " ".join(parts)


# ---------------------------------------------------------------------------
# Web lookup (DuckDuckGo Instant Answers + Wikipedia, no key needed)
# ---------------------------------------------------------------------------

_CURRENT_EVENT_HINTS = (
    "latest", "today", "tonight", "this week", "current", "currently",
    "news", "who won", "score", "price of", "stock price", "exchange rate",
    "release date", "when does", "when is the next", "happening",
)


def looks_like_current_events(message: str) -> bool:
    lowered = message.lower()
    if any(hint in lowered for hint in _CURRENT_EVENT_HINTS):
        return True
    # A recent/future year usually means "look this up, don't guess".
    return bool(re.search(r"\b20(2[4-9]|[3-9]\d)\b", lowered))


def _duckduckgo_lookup(query: str) -> tuple[list[str], list[dict]]:
    url = "https://api.duckduckgo.com/?" + urllib.parse.urlencode(
        {"q": query, "format": "json", "no_html": 1, "skip_disambig": 1}
    )
    data = http_get_json(url)
    snippets: list[str] = []
    sources: list[dict] = []

    answer = (data.get("Answer") or "").strip()
    if answer:
        snippets.append(answer)
    abstract = (data.get("AbstractText") or "").strip()
    if abstract:
        snippets.append(abstract)
        if data.get("AbstractURL"):
            sources.append(
                {
                    "title": data.get("Heading") or "DuckDuckGo",
                    "url": data["AbstractURL"],
                }
            )
    definition = (data.get("Definition") or "").strip()
    if definition:
        snippets.append(definition)
        if data.get("DefinitionURL"):
            sources.append({"title": "Definition", "url": data["DefinitionURL"]})

    def walk_topics(topics: list) -> None:
        for topic in topics:
            if len(snippets) >= 6:
                return
            if isinstance(topic, dict) and topic.get("Topics"):
                walk_topics(topic["Topics"])
            elif isinstance(topic, dict) and topic.get("Text"):
                snippets.append(topic["Text"].strip())
                if topic.get("FirstURL"):
                    sources.append(
                        {"title": topic["Text"][:80], "url": topic["FirstURL"]}
                    )

    walk_topics(data.get("RelatedTopics") or [])
    return snippets, sources


def _wikipedia_lookup(query: str) -> tuple[list[str], list[dict]]:
    # Full-text search (not opensearch) so natural questions like
    # "What is the capital of France?" still find the right article.
    search_url = "https://en.wikipedia.org/w/api.php?" + urllib.parse.urlencode(
        {
            "action": "query",
            "generator": "search",
            "gsrsearch": query,
            "gsrlimit": 2,
            "prop": "extracts|info",
            "exintro": 1,
            "explaintext": 1,
            "exsentences": 3,
            "inprop": "url",
            "format": "json",
        }
    )
    data = http_get_json(search_url)
    pages = (data.get("query") or {}).get("pages") or {}
    snippets: list[str] = []
    sources: list[dict] = []
    for page in sorted(pages.values(), key=lambda p: p.get("index", 99)):
        extract = (page.get("extract") or "").strip()
        title = page.get("title") or ""
        if extract and title:
            snippets.append("{}: {}".format(title, extract))
            if page.get("fullurl"):
                sources.append(
                    {"title": "Wikipedia: " + title, "url": page["fullurl"]}
                )
    return snippets, sources


def _clean_search_query(message: str) -> str:
    """Turn a chat question into search terms APIs understand better.

    "What is the capital of France?" -> "capital of France"
    """
    query = message.strip().rstrip("?.! ")
    query = re.sub(
        r"^(please\s+)?(tell me about|explain|search( the web)? for|look up|"
        r"what|who|when|where|why|how|which)\b\s*",
        "",
        query,
        flags=re.IGNORECASE,
    )
    query = re.sub(
        r"^(is|are|was|were|do|does|did|can|could|the|a|an)\b\s*",
        "",
        query,
        flags=re.IGNORECASE,
    )
    query = re.sub(r"^(is|are|was|were)\b\s*", "", query, flags=re.IGNORECASE)
    return query.strip() or message.strip()


def web_lookup(query: str) -> tuple[str, list[dict]]:
    """Return ``(context_text, sources)`` from free web APIs.

    Either source failing (offline, rate-limited, ...) is fine — the other
    may still answer, and an empty result just means "no context found".
    """
    snippets: list[str] = []
    sources: list[dict] = []
    # Run both lookups in parallel so one slow API can't stall the reply.
    from concurrent.futures import ThreadPoolExecutor

    with ThreadPoolExecutor(max_workers=2) as pool:
        search_query = _clean_search_query(query)
        futures = [
            pool.submit(lookup, search_query)
            for lookup in (_duckduckgo_lookup, _wikipedia_lookup)
        ]
        for future in futures:
            try:
                found_snippets, found_sources = future.result(
                    timeout=HTTP_TIMEOUT + 2
                )
            except Exception:
                continue
            snippets.extend(found_snippets)
            sources.extend(found_sources)

    # De-duplicate while keeping order, and keep the context compact.
    seen_urls: set[str] = set()
    unique_sources = []
    for source in sources:
        if source["url"] not in seen_urls:
            seen_urls.add(source["url"])
            unique_sources.append(source)
    context = "\n\n".join(dict.fromkeys(s for s in snippets if s))[:4000]
    return context, unique_sources[:6]


# ---------------------------------------------------------------------------
# Gemini
# ---------------------------------------------------------------------------

def ask_gemini(message: str, history: list[dict], context: str) -> str:
    """Send the conversation to Gemini. Imports google-genai lazily."""
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=get_api_key())
    contents = []
    for item in history:
        role = "model" if item["role"] in ("assistant", "model") else "user"
        contents.append(
            {"role": role, "parts": [{"text": item["content"]}]}
        )
    prompt = message
    if context:
        prompt = (
            "{}\n\n---\nLive context from the internet (use it, and cite "
            "the sources by name):\n{}".format(message, context)
        )
    contents.append({"role": "user", "parts": [{"text": prompt}]})

    response = client.models.generate_content(
        model=get_model(),
        contents=contents,
        config=types.GenerateContentConfig(system_instruction=SYSTEM_PROMPT),
    )
    text = (getattr(response, "text", "") or "").strip()
    if not text:
        raise RuntimeError("Gemini returned an empty response")
    return text


# ---------------------------------------------------------------------------
# Chat logic (kept separate from HTTP so it is easy to test)
# ---------------------------------------------------------------------------

def _validate_chat_payload(payload) -> tuple[str, list[dict], bool]:
    """Validate a /api/chat body. Raises ``ValueError`` with a client-safe msg."""
    if not isinstance(payload, dict):
        raise ValueError("Request body must be a JSON object.")
    message = payload.get("message")
    if not isinstance(message, str) or not message.strip():
        raise ValueError("Field 'message' must be a non-empty string.")
    message = message.strip()
    if len(message) > MAX_MESSAGE_CHARS:
        raise ValueError(
            "Message is too long (max {} characters).".format(MAX_MESSAGE_CHARS)
        )

    history = payload.get("history") or []
    if not isinstance(history, list):
        raise ValueError("Field 'history' must be a list.")
    clean_history: list[dict] = []
    for item in history[-MAX_HISTORY_ITEMS:]:
        if not isinstance(item, dict):
            continue
        role = item.get("role")
        content = item.get("content")
        if role not in ("user", "assistant", "model"):
            continue
        if not isinstance(content, str) or not content.strip():
            continue
        clean_history.append(
            {"role": role, "content": content.strip()[:MAX_HISTORY_CHARS]}
        )

    web_search = payload.get("web_search", False)
    if not isinstance(web_search, bool):
        raise ValueError("Field 'web_search' must be true or false.")
    return message, clean_history, web_search


def handle_chat(payload) -> tuple[int, dict]:
    """Core /api/chat logic. Returns ``(http_status, json_body)``."""
    try:
        message, history, web_search = _validate_chat_payload(payload)
    except ValueError as exc:
        return 400, {"error": str(exc)}

    weather = None
    context_parts: list[str] = []
    sources: list[dict] = []

    if is_weather_question(message):
        city = extract_city(message)
        if city:
            weather = fetch_weather(city)
            if weather:
                context_parts.append(format_weather(weather))
                sources.append(
                    {"title": "wttr.in weather", "url": "https://wttr.in/"}
                )

    want_web = web_search or looks_like_current_events(message)
    web_context = ""
    if want_web:
        web_context, web_sources = web_lookup(message)
        if web_context:
            context_parts.append(web_context)
            sources.extend(web_sources)

    context = "\n\n".join(context_parts)

    if get_api_key():
        try:
            reply = ask_gemini(message, history, context)
        except Exception as exc:  # missing package, bad key, quota, offline...
            if weather:
                reply = format_weather(weather)
            elif web_context:
                reply = web_context
            else:
                return 502, {
                    "error": (
                        "I couldn't reach Gemini just now ({}). Check your "
                        "API key and internet connection, then try again."
                        .format(type(exc).__name__)
                    )
                }
    elif weather:
        reply = format_weather(weather)
    elif web_context:
        reply = web_context
    elif is_weather_question(message):
        reply = (
            "I couldn't fetch the weather just now — check the city name and "
            "your internet connection, then ask again. (Weather works "
            "without an API key.)"
        )
    else:
        reply = SETUP_REPLY

    body: dict = {"reply": reply, "sources": sources}
    if weather:
        body["weather"] = weather
    return 200, body


# ---------------------------------------------------------------------------
# HTTP layer
# ---------------------------------------------------------------------------

_CONTENT_TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".ico": "image/x-icon",
}


class AstroBotHandler(BaseHTTPRequestHandler):
    server_version = "AstroBot/2.0"

    # -- helpers ---------------------------------------------------------
    def _send(self, status: int, body: bytes, content_type: str) -> None:
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; connect-src 'self'",
        )
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def _send_json(self, status: int, payload: dict) -> None:
        self._send(
            status,
            json.dumps(payload).encode("utf-8"),
            "application/json; charset=utf-8",
        )

    def log_message(self, format: str, *args) -> None:  # noqa: A002
        sys.stderr.write(
            "{} - {}\n".format(self.address_string(), format % args)
        )

    # -- routes ----------------------------------------------------------
    def do_GET(self) -> None:
        path = urllib.parse.urlparse(self.path).path
        if path == "/api/health":
            self._send_json(
                200,
                {
                    "ok": True,
                    "gemini_configured": bool(get_api_key()),
                    "model": get_model(),
                },
            )
            return
        if path in ("/", "/index.html"):
            self._serve_static("index.html")
            return
        if path.startswith("/static/"):
            self._serve_static(path[len("/static/"):])
            return
        self._send_json(404, {"error": "Not found."})

    do_HEAD = do_GET

    def do_POST(self) -> None:
        path = urllib.parse.urlparse(self.path).path
        if path != "/api/chat":
            self._send_json(404, {"error": "Not found."})
            return

        try:
            length = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            length = 0
        if length <= 0:
            self._send_json(400, {"error": "Request body is empty."})
            return
        if length > MAX_BODY_BYTES:
            self._send_json(413, {"error": "Request body is too large."})
            return

        raw = self.rfile.read(length)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            self._send_json(400, {"error": "Request body must be valid JSON."})
            return

        status, body = handle_chat(payload)
        self._send_json(status, body)

    def _serve_static(self, relative: str) -> None:
        # Resolve inside STATIC_DIR and refuse anything that escapes it.
        candidate = (STATIC_DIR / urllib.parse.unquote(relative)).resolve()
        if STATIC_DIR.resolve() not in candidate.parents or not candidate.is_file():
            self._send_json(404, {"error": "Not found."})
            return
        content_type = _CONTENT_TYPES.get(
            candidate.suffix.lower(), "application/octet-stream"
        )
        self._send(200, candidate.read_bytes(), content_type)


def main() -> int:
    load_dotenv()
    raw_port = os.environ.get("PORT", "8000").strip()
    try:
        port = int(raw_port)
        if not 1 <= port <= 65535:
            raise ValueError
    except ValueError:
        print("Invalid PORT value: {!r}".format(raw_port), file=sys.stderr)
        return 2

    server = ThreadingHTTPServer(("127.0.0.1", port), AstroBotHandler)
    print("AstroBot is running at http://127.0.0.1:{}".format(port))
    if get_api_key():
        print("Gemini: configured (model: {})".format(get_model()))
    else:
        print(
            "Gemini: no API key found — weather and web lookup still work. "
            "Set GEMINI_API_KEY (see .env.example) for full chat."
        )
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\nBye!")
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
