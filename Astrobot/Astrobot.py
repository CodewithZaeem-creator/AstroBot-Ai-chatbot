"""
AstroBot - legacy desktop AI chatbot (CustomTkinter) with copy feature.

This is the original desktop UI, kept as an alternative. The recommended
version is the web UI in Astrobot/web/ (HTML/CSS/JavaScript):

    python Astrobot/web/server.py

Both read the Gemini API key from the GEMINI_API_KEY / GOOGLE_API_KEY
environment variable, or from a .env file in the project root / Astrobot
folder (see .env.example). Never hardcode a real key in this file.
"""

import os
import re
import threading
import urllib.parse
from pathlib import Path

import customtkinter as ctk
import pyperclip  # For clipboard operations
import requests
from google import genai


# ============================================================================
# API CONFIGURATION
# ============================================================================

def _load_dotenv() -> None:
    """Load KEY=value pairs from a local .env (real env vars win)."""
    here = Path(__file__).resolve().parent
    for env_path in (here.parent / ".env", here / ".env"):
        try:
            lines = env_path.read_text(encoding="utf-8").splitlines()
        except OSError:
            continue
        for line in lines:
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            key, _, value = line.partition("=")
            os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


_load_dotenv()
API_KEY = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
MODEL = os.environ.get("GEMINI_MODEL", "").strip() or "gemini-3.5-flash"
client = genai.Client(api_key=API_KEY) if API_KEY else None

# ============================================================================
# AstroBot CLIENT FUNCTIONS (embedded)
# ============================================================================

def extract_city(prompt: str) -> str:
    """Extract a possibly multi-word city, e.g. 'weather in New York?'."""
    match = re.search(
        r"weather\s+(?:like\s+)?(?:in|for|at)\s+(.+)", prompt, re.IGNORECASE
    )
    if not match:
        return "London"
    stopwords = {"today", "tomorrow", "tonight", "now", "please", "right"}
    words = []
    for word in match.group(1).strip(" ?.!").split():
        clean = word.strip("?.!,;:")
        if not clean or clean.lower() in stopwords:
            break
        words.append(clean)
        if len(words) >= 4:
            break
    return " ".join(words) or "London"


def get_weather(city: str) -> str:
    """Fetch real-time weather data from wttr.in (free, no API key)"""
    try:
        url = f"https://wttr.in/{urllib.parse.quote(city)}?format=j1"
        response = requests.get(url, timeout=8)
        response.raise_for_status()
        data = response.json()
        current = data['current_condition'][0]
        temp = current['temp_C']
        feels_like = current.get('FeelsLikeC', temp)
        condition = current['weatherDesc'][0]['value']
        humidity = current.get('humidity', '?')
        wind = current.get('windspeedKmph', '?')
        return (
            f"Weather in {city}: {temp}°C (feels like {feels_like}°C), "
            f"{condition}, humidity {humidity}%, wind {wind} km/h"
        )
    except Exception:
        return "Could not fetch weather data"


def ask_AstroBot(prompt: str) -> str:
    """
    Send prompt to AstroBot and get response.
    Automatically detects if user is asking about weather and enriches the prompt.
    """
    # Check if user is asking about weather (works even without a key)
    weather_info = None
    if "weather" in prompt.lower():
        weather_info = get_weather(extract_city(prompt))

    if client is None:
        if weather_info and "Could not" not in weather_info:
            return weather_info
        return (
            "AstroBot needs a Gemini API key first. Set the GEMINI_API_KEY "
            "environment variable, or copy .env.example to .env in the "
            "project root and paste your key there, then restart. "
            "Get a free key at https://aistudio.google.com/apikey"
        )

    try:
        if weather_info:
            enhanced_prompt = f"{prompt}\n\nCurrent real-time info: {weather_info}"
        else:
            enhanced_prompt = prompt

        # Call gemini API
        response = client.models.generate_content(
            model=MODEL,
            contents=enhanced_prompt,
        )

        return response.text

    except Exception as e:
        if weather_info and "Could not" not in weather_info:
            return weather_info
        return f"AstroBot Error: {str(e)}\n\nCheck your API key and internet connection."

# ============================================================================
# GUI APPLICATION (embedded)
# ============================================================================

class ChatGUI:
    """
    Modern desktop AI chatbot GUI with smooth threading, enhanced styling, and copy feature.
    All-in-one class with no external dependencies.
    """

    def __init__(self):
        # ===== WINDOW SETUP =====
        ctk.set_appearance_mode("dark")
        ctk.set_default_color_theme("blue")

        self.window = ctk.CTk()
        self.window.title("💬 AstroBot")
        self.window.geometry("1000x700")
        self.window.minsize(700, 500)

        # Configure grid weights for responsive layout
        self.window.grid_rowconfigure(2, weight=1)
        self.window.grid_columnconfigure(0, weight=1)

        # ===== CUSTOM FONTS =====
        self.header_font = ("Segoe UI", 16, "bold")
        self.message_font = ("Segoe UI", 10)
        self.status_font = ("Segoe UI", 9)
        self.button_font = ("Segoe UI", 8)

        # ===== HEADER FRAME =====
        self.header_frame = ctk.CTkFrame(self.window, fg_color="#1a1a2e", corner_radius=0)
        self.header_frame.grid(row=0, column=0, sticky="ew")
        self.header_frame.grid_columnconfigure(0, weight=1)

        title_label = ctk.CTkLabel(
            self.header_frame,
            text="💬 Astrobot - Power by google gemini",
            font=self.header_font,
            text_color="#00D9FF"
        )
        title_label.pack(pady=12)

        # ===== SEPARATOR =====
        separator = ctk.CTkFrame(self.window, fg_color="#00D9FF", height=2)
        separator.grid(row=1, column=0, sticky="ew")

        # ===== CHAT AREA =====
        self.chat_frame = ctk.CTkScrollableFrame(
            self.window,
            fg_color="#0f0f1e",
            corner_radius=10
        )
        self.chat_frame.grid(
            row=2,
            column=0,
            sticky="nsew",
            padx=15,
            pady=15
        )
        self.chat_frame.grid_columnconfigure(0, weight=1)

        # Welcome message
        self._add_ai_message("Hello! I'm AstroBot, your AI assistant. Ask me anything!\n\n💡 Tips:\n• Ask me weather questions (e.g., 'weather in London')\n• I have access to current information\n• Press Enter or click Send to submit\n• Click 📋 to copy any message")

        # ===== INPUT AREA =====
        self.input_frame = ctk.CTkFrame(self.window, fg_color="#1a1a2e")
        self.input_frame.grid(row=3, column=0, sticky="ew", padx=15, pady=15)
        self.input_frame.grid_columnconfigure(0, weight=1)

        # Entry field
        self.entry = ctk.CTkEntry(
            self.input_frame,
            placeholder_text="Type your message here... (Press Enter to send)",
            font=self.message_font,
            height=45,
            fg_color="#16213e",
            border_color="#00D9FF",
            border_width=2,
            text_color="#00D9FF"
        )
        self.entry.grid(row=0, column=0, sticky="ew", padx=(0, 10))
        self.entry.bind("<Return>", lambda event: self.send_message())

        # Send button
        self.send_button = ctk.CTkButton(
            self.input_frame,
            text="Send 📤",
            command=self.send_message,
            font=self.message_font,
            fg_color="#00D9FF",
            text_color="#0f0f1e",
            hover_color="#00B8CC",
            width=100,
            height=45
        )
        self.send_button.grid(row=0, column=1, padx=(0, 10))

        # Status indicator
        self.status_label = ctk.CTkLabel(
            self.input_frame,
            text="",
            text_color="#FFA500",
            font=self.status_font
        )
        self.status_label.grid(row=0, column=2)

        # Focus on entry
        self.entry.focus()

    def _add_user_message(self, text: str):
        """Display user message with enhanced styling and copy button"""
        # Container frame for message + button
        container = ctk.CTkFrame(self.chat_frame, fg_color="transparent")
        container.pack(anchor="e", pady=10, padx=10, fill="x")
        container.grid_columnconfigure(0, weight=1)

        # Message frame
        msg_frame = ctk.CTkFrame(
            container,
            fg_color="#0f3460",
            corner_radius=12,
            border_width=1,
            border_color="#00D9FF"
        )
        msg_frame.grid(row=0, column=0, sticky="ew")

        # Message label
        label = ctk.CTkLabel(
            msg_frame,
            text=f"👤 You:\n{text}",
            anchor="e",
            justify="right",
            wraplength=500,
            text_color="#00D9FF",
            font=self.message_font
        )
        label.pack(anchor="e", padx=15, pady=12, fill="x")

        # Copy button
        copy_btn = ctk.CTkButton(
            container,
            text="📋",
            width=35,
            height=35,
            font=self.button_font,
            fg_color="#00D9FF",
            text_color="#0f0f1e",
            hover_color="#00B8CC",
            command=lambda: self._copy_to_clipboard(text, "User message copied!")
        )
        copy_btn.grid(row=0, column=1, padx=(10, 0))

        # Auto-scroll to bottom
        self.chat_frame._parent_canvas.yview_moveto(1.0)

    def _add_ai_message(self, text: str):
        """Display AI message with enhanced styling and copy button"""
        # Container frame for message + button
        container = ctk.CTkFrame(self.chat_frame, fg_color="transparent")
        container.pack(anchor="w", pady=10, padx=10, fill="x")
        container.grid_columnconfigure(0, weight=1)

        # Message frame
        msg_frame = ctk.CTkFrame(
            container,
            fg_color="#16213e",
            corner_radius=12,
            border_width=1,
            border_color="#00FF41"
        )
        msg_frame.grid(row=0, column=0, sticky="ew")

        # Message label
        label = ctk.CTkLabel(
            msg_frame,
            text=f"🤖 AstroBot:\n{text}",
            anchor="w",
            justify="left",
            wraplength=500,
            text_color="#00FF41",
            font=self.message_font
        )
        label.pack(anchor="w", padx=15, pady=12, fill="x")

        # Copy button
        copy_btn = ctk.CTkButton(
            container,
            text="📋",
            width=35,
            height=35,
            font=self.button_font,
            fg_color="#00FF41",
            text_color="#0f0f1e",
            hover_color="#00DD33",
            command=lambda: self._copy_to_clipboard(text, "AI response copied!")
        )
        copy_btn.grid(row=0, column=1, padx=(10, 0))

        # Auto-scroll to bottom
        self.chat_frame._parent_canvas.yview_moveto(1.0)

    def _copy_to_clipboard(self, text: str, feedback_message: str):
        """
        Copy text to clipboard and show feedback.
        Uses pyperclip for cross-platform compatibility.
        """
        try:
            pyperclip.copy(text)
            
            # Show temporary feedback
            original_text = self.status_label.cget("text")
            self.status_label.configure(text=f"✅ {feedback_message}", text_color="#00FF41")
            
            # Reset after 2 seconds
            self.window.after(2000, lambda: self.status_label.configure(text=original_text, text_color="#FFA500"))
        except Exception as e:
            self.status_label.configure(text=f"❌ Copy failed: {str(e)}", text_color="#FF6B6B")

    def send_message(self):
        """Handle message sending with threading to prevent GUI freeze"""
        message = self.entry.get().strip()

        if not message:
            return

        # Display user message
        self._add_user_message(message)
        
        # Clear input
        self.entry.delete(0, "end")

        # Show loading indicator
        self.status_label.configure(text="⏳ Thinking...", text_color="#FFA500")
        self.send_button.configure(state="disabled")
        self.entry.configure(state="disabled")

        # Run AI request in background thread (prevents GUI freeze)
        thread = threading.Thread(target=self._get_ai_response, args=(message,))
        thread.daemon = True
        thread.start()

    def _get_ai_response(self, message: str):
        """
        Fetch AI response in background thread.
        This runs without freezing the GUI.
        """
        response = ask_AstroBot(message)
        
        # Update GUI safely from main thread
        self.window.after(0, self._display_ai_response, response)

    def _display_ai_response(self, response: str):
        """Display AI response and re-enable input"""
        self._add_ai_message(response)
        
        # Hide loading indicator
        self.status_label.configure(text="", text_color="#FFA500")
        
        # Re-enable input
        self.send_button.configure(state="normal")
        self.entry.configure(state="normal")
        self.entry.focus()

    def run(self):
        """Start the application"""
        self.window.mainloop()


# ============================================================================
# MAIN ENTRY POINT
# ============================================================================

if __name__ == "__main__":
    app = ChatGUI()
    app.run()
