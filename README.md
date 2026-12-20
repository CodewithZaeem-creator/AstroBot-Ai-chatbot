# 🤖 AstroBot

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue?style=flat&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Google Gemini API](https://img.shields.io/badge/API-Google%20Gemini-orange?style=flat&logo=google&logoColor=white)](https://ai.google.dev/)

AstroBot is an AI chatbot powered by **Google Gemini**, with a modern web UI
(HTML/CSS/JavaScript), live weather, and internet search. It can also run as
the original CustomTkinter desktop app.

## ✨ Features

- 💬 **Web chat UI** — polished, responsive, dark/light themes, works on phone and desktop
- 🗂️ **Multiple saved conversations** — stored in your browser (localStorage), delete anytime
- 🌐 **Internet access** — optional web search (DuckDuckGo + Wikipedia) with source links, automatically used for current-events questions
- 🌤️ **Live weather** — ask "weather in New York" and get temperature, feels-like, humidity, and wind (via wttr.in, no key needed)
- 🧠 **Conversation memory** — AstroBot remembers the current chat's context
- 🎤 **Voice input** and 🔊 **read-aloud** replies (where your browser supports them)
- 📋 **Copy any message**, ⬇️ **export a chat** as Markdown
- 🔒 **Your API key stays on the server** — it's never sent to the browser
- 🖥️ **Legacy desktop app** — the original Tkinter UI is still included

## 🚀 Quick start (web UI)

You need Python 3.10+ and a free Gemini API key from
[Google AI Studio](https://aistudio.google.com/apikey).

```bash
# 1. Clone
git clone https://github.com/CodewithZaeem-creator/AstroBot-Ai-chatbot.git
cd AstroBot-Ai-chatbot

# 2. Install dependencies
pip install -r Astrobot/requirements.txt

# 3. Add your API key
cp .env.example .env        # then edit .env and paste your key after GEMINI_API_KEY=

# 4. Run
python Astrobot/web/server.py
```

Then open **http://127.0.0.1:8000** in your browser. 🎉

> No key yet? The server still runs — weather questions and web search work
> without one, and the UI will tell you how to add the key.

### Configuration

Settings come from environment variables or a `.env` file in the project
root (see `.env.example`):

| Variable | Default | What it does |
|----------|---------|--------------|
| `GEMINI_API_KEY` | — | Your Gemini API key (`GOOGLE_API_KEY` also works) |
| `GEMINI_MODEL` | `gemini-3.5-flash` | Which Gemini model to use |
| `PORT` | `8000` | Port for the web server (binds to `127.0.0.1` only) |

## 🖥️ Legacy desktop app

```bash
pip install -r Astrobot/requirements.txt
python Astrobot/Astrobot.py
```

It uses the same `.env` / environment variables for the API key.

## 📁 Project structure

```
AstroBot-Ai-chatbot/
├── .env.example            # copy to .env and add your key
├── Astrobot/
│   ├── Astrobot.py         # legacy desktop app (CustomTkinter)
│   ├── requirements.txt    # slim dependency list
│   └── web/
│       ├── server.py       # stdlib web server + JSON APIs
│       ├── test_server.py  # offline unit tests
│       └── static/
│           ├── index.html  # chat UI
│           ├── styles.css  # themes + responsive layout
│           └── app.js      # chat logic, voice, export, …
└── README.md
```

The web server uses only the Python standard library for HTTP; the only
real dependencies are `google-genai` (chat) and, for the desktop app,
`customtkinter` + `pyperclip`.

### API

- `GET /api/health` → `{"ok": true, "gemini_configured": true, "model": "gemini-3.5-flash"}`
- `POST /api/chat` with `{"message": "…", "history": [{"role": "user", "content": "…"}], "web_search": false}`
  → `{"reply": "…", "sources": [{"title": "…", "url": "…"}], "weather": {…}}`

## 🧪 Tests

Offline unit tests (no network, no API key needed):

```bash
python -m unittest discover -s Astrobot/web -v
```

## 👨‍💻 Author

**Zaeem** (CodewithZaeem-creator)

- 🐙 GitHub: [@CodewithZaeem-creator](https://github.com/CodewithZaeem-creator)

## 📄 License

MIT — see [LICENSE](LICENSE).
