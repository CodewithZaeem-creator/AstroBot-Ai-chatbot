#!/usr/bin/env python3
"""Offline unit tests for the AstroBot web server.

Run from the repo root:

    python -m unittest discover -s Astrobot/web -v
    # or
    python Astrobot/web/test_server.py

No network and no API key are needed: weather/web/Gemini calls are mocked.
"""

import json
import os
import sys
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import server  # noqa: E402


class ExtractCityTests(unittest.TestCase):
    def test_single_word_city(self):
        self.assertEqual(server.extract_city("What's the weather in London?"), "London")

    def test_multi_word_city(self):
        self.assertEqual(
            server.extract_city("weather in New York"), "New York"
        )
        self.assertEqual(
            server.extract_city("What's the weather like in San Francisco today?"),
            "San Francisco",
        )

    def test_strips_punctuation_and_filler(self):
        self.assertEqual(
            server.extract_city("temperature in Stockholm, please!"), "Stockholm"
        )

    def test_no_city(self):
        self.assertIsNone(server.extract_city("hello there"))
        self.assertIsNone(server.extract_city("what is the weather"))


class ParseEnvTests(unittest.TestCase):
    def test_parses_pairs_comments_and_quotes(self):
        values = server.parse_env_text(
            "# comment\n"
            "GEMINI_API_KEY=abc123\n"
            'GEMINI_MODEL="gemini-3.5-flash"\n'
            "export PORT=9000\n"
            "EMPTY=\n"
            "not a pair\n"
        )
        self.assertEqual(values["GEMINI_API_KEY"], "abc123")
        self.assertEqual(values["GEMINI_MODEL"], "gemini-3.5-flash")
        self.assertEqual(values["PORT"], "9000")
        self.assertEqual(values["EMPTY"], "")
        self.assertNotIn("not a pair", values)

    def test_load_dotenv_does_not_override_real_env(self):
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            env_file = Path(tmp) / ".env"
            env_file.write_text("ASTROBOT_TEST_KEY=from-file\n", encoding="utf-8")
            with mock.patch.dict(os.environ, {"ASTROBOT_TEST_KEY": "from-env"}):
                server.load_dotenv([env_file])
                self.assertEqual(os.environ["ASTROBOT_TEST_KEY"], "from-env")


class CleanSearchQueryTests(unittest.TestCase):
    def test_strips_question_words(self):
        self.assertEqual(
            server._clean_search_query("What is the capital of France?"),
            "the capital of France",
        )
        self.assertEqual(
            server._clean_search_query("Tell me about black holes"),
            "black holes",
        )
        self.assertEqual(
            server._clean_search_query("latest AI news"), "latest AI news"
        )


class FormatWeatherTests(unittest.TestCase):
    def test_format_includes_details(self):
        text = server.format_weather(
            {
                "location": "Stockholm, Sweden",
                "temp_c": "4",
                "feels_like_c": "1",
                "condition": "Partly cloudy",
                "humidity": "72",
                "wind_kmph": "15",
                "wind_dir": "NW",
            }
        )
        self.assertIn("Stockholm, Sweden", text)
        self.assertIn("4°C", text)
        self.assertIn("feels like 1°C", text)
        self.assertIn("humidity 72%", text)
        self.assertIn("wind 15 km/h", text)


class HandleChatTests(unittest.TestCase):
    def test_rejects_bad_payloads(self):
        for payload in (None, {}, {"message": ""}, {"message": 42},
                        {"message": "x" * 5000},
                        {"message": "hi", "web_search": "yes"}):
            status, body = server.handle_chat(payload)
            self.assertEqual(status, 400, payload)
            self.assertIn("error", body)

    def test_no_key_friendly_setup_reply(self):
        with mock.patch.object(server, "get_api_key", return_value=None):
            status, body = server.handle_chat({"message": "Tell me a joke"})
        self.assertEqual(status, 200)
        self.assertIn("GEMINI_API_KEY", body["reply"])
        self.assertEqual(body["sources"], [])

    def test_no_key_weather_still_works(self):
        weather = {
            "city": "Stockholm", "location": "Stockholm, Sweden",
            "temp_c": "4", "feels_like_c": "4", "condition": "Clear",
            "humidity": "60", "wind_kmph": "10", "wind_dir": "N",
        }
        with mock.patch.object(server, "get_api_key", return_value=None), \
                mock.patch.object(server, "fetch_weather", return_value=weather):
            status, body = server.handle_chat(
                {"message": "What's the weather in Stockholm?"}
            )
        self.assertEqual(status, 200)
        self.assertIn("Stockholm", body["reply"])
        self.assertEqual(body["weather"]["temp_c"], "4")

    def test_no_key_web_lookup_still_works(self):
        with mock.patch.object(server, "get_api_key", return_value=None), \
                mock.patch.object(
                    server, "web_lookup",
                    return_value=("Paris is the capital of France.",
                                  [{"title": "Wikipedia: Paris",
                                    "url": "https://en.wikipedia.org/wiki/Paris"}]),
                ):
            status, body = server.handle_chat(
                {"message": "What is the capital of France?", "web_search": True}
            )
        self.assertEqual(status, 200)
        self.assertIn("Paris", body["reply"])
        self.assertEqual(len(body["sources"]), 1)

    def test_with_key_history_and_context_passed(self):
        captured = {}

        def fake_gemini(message, history, context):
            captured.update(message=message, history=history, context=context)
            return "mocked reply"

        with mock.patch.object(server, "get_api_key", return_value="test-key"), \
                mock.patch.object(server, "ask_gemini", side_effect=fake_gemini):
            status, body = server.handle_chat(
                {
                    "message": "And tomorrow?",
                    "history": [
                        {"role": "user", "content": "Hi"},
                        {"role": "assistant", "content": "Hello!"},
                        {"role": "system", "content": "ignore me"},
                    ],
                }
            )
        self.assertEqual(status, 200)
        self.assertEqual(body["reply"], "mocked reply")
        self.assertEqual(len(captured["history"]), 2)  # system role dropped


class HttpLayerTests(unittest.TestCase):
    """Smoke-test the real HTTP handler on an ephemeral port (offline)."""

    @classmethod
    def setUpClass(cls):
        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.AstroBotHandler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()

    def _get(self, path):
        with urllib.request.urlopen(
            "http://127.0.0.1:{}{}".format(self.port, path), timeout=5
        ) as response:
            return response.status, response.headers, response.read()

    def test_health(self):
        with mock.patch.object(server, "get_api_key", return_value=None):
            status, headers, body = self._get("/api/health")
        data = json.loads(body)
        self.assertEqual(status, 200)
        self.assertTrue(data["ok"])
        self.assertFalse(data["gemini_configured"])
        self.assertIn("model", data)
        self.assertIn("application/json", headers["Content-Type"])

    def test_index_and_static_assets(self):
        status, _, body = self._get("/")
        self.assertEqual(status, 200)
        self.assertIn(b"AstroBot", body)
        for asset in ("/static/styles.css", "/static/app.js"):
            status, _, _ = self._get(asset)
            self.assertEqual(status, 200, asset)

    def test_path_traversal_blocked(self):
        for path in ("/static/../server.py", "/static/%2e%2e/server.py",
                     "/static/../../README.md"):
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self._get(path)
            self.assertEqual(ctx.exception.code, 404, path)

    def test_chat_endpoint_no_key(self):
        request = urllib.request.Request(
            "http://127.0.0.1:{}/api/chat".format(self.port),
            data=json.dumps({"message": "hello"}).encode("utf-8"),
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with mock.patch.object(server, "get_api_key", return_value=None):
            with urllib.request.urlopen(request, timeout=5) as response:
                data = json.loads(response.read())
        self.assertIn("reply", data)

    def test_chat_endpoint_rejects_garbage(self):
        request = urllib.request.Request(
            "http://127.0.0.1:{}/api/chat".format(self.port),
            data=b"not json",
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with self.assertRaises(urllib.error.HTTPError) as ctx:
            urllib.request.urlopen(request, timeout=5)
        self.assertEqual(ctx.exception.code, 400)


if __name__ == "__main__":
    unittest.main(verbosity=2)
