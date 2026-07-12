# 💬 AstroBot

[![Python 3.14+](https://img.shields.io/badge/Python-3.14%2B-blue?style=flat&logo=python&logoColor=white)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Google Gemini API](https://img.shields.io/badge/API-Google%20Gemini-orange?style=flat&logo=google&logoColor=white)](https://ai.google.dev/)
[![Status: Active](https://img.shields.io/badge/Status-Active-green?style=flat)](https://github.com)

A modern, feature-rich desktop AI chatbot powered by **Google Gemini API**. AstroBot delivers intelligent conversations with a sleek dark-themed GUI, real-time weather integration, and seamless clipboard functionality.

---

## ✨ Features

| Feature | Description |
|---------|-------------|
| 🤖 **AI-Powered Conversations** | Real-time responses using Google Gemini's latest models |
| 💨 **Non-Blocking GUI** | Smooth interactions with background threading—no more frozen screens |
| 🌤️ **Live Weather Data** | Automatically fetch real-time weather information (free, no API key needed) |
| 📋 **One-Click Copy** | Copy any message to clipboard with a single click |
| 🎨 **Modern Dark Theme** | Sleek cyberpunk-inspired UI with cyan and neon green accents |
| ⚡ **Instant Feedback** | Real-time loading indicators and status messages |
| 🔄 **Auto-Scrolling** | Chat automatically scrolls to the latest message |
| 📱 **Responsive Design** | Adapts to different window sizes |

---

## 🎯 Demo

```
User: What's the weather in London?

AstroBot: 🤖 Gemini:
London currently has a temperature of 12°C with 
partly cloudy conditions and a humidity level of 72%. 
It's a mild day with light winds at 15 km/h...

[Click 📋 to copy the response]
```

---

## 🛠️ Technology Stack

| Technology | Purpose |
|-----------|---------|
| **Python 3.13+** | Core programming language |
| **CustomTkinter** | Modern GUI framework with dark theme support |
| **Google Gemini API** | Advanced AI language model |
| **Requests** | HTTP library for weather API calls |
| **Pyperclip** | Cross-platform clipboard access |
| **Threading** | Non-blocking asynchronous operations |

---

## 📋 Requirements

- Python 3.13 or higher
- 50MB free disk space
- Active internet connection
- Google Gemini API key (free)

---

## 🚀 Installation

### Step 1: Clone the Repository

```bash
git clone https://github.com/CodewithZaeem-creator/astrobot.git
cd astrobot
```

### Step 2: Install Dependencies

```bash
pip install -r requirements.txt
```

**Required packages:**
- `customtkinter` - GUI framework
- `google-genai` - Gemini API client
- `requests` - Weather data fetching
- `pyperclip` - Clipboard operations

### Step 3: Get Your API Key

1. Visit [Google AI Studio](https://ai.google.dev/)
2. Click **"Get API Key"**
3. Create a new API key (it's free!)
4. Copy your API key

### Step 4: Add Your API Key

Open `Astrobot.py` and replace:

```python
API_KEY = "YOUR_API_KEY_HERE"
```

With your actual API key:

```python
API_KEY = "sk_abcdef123456789..."
```

### Step 5: Run the Application

```bash
python Astrobot.py
```

The AstroBot window will appear! 🎉

---

## 📖 Usage Guide

### Starting a Conversation

1. **Type your message** in the input field at the bottom
2. **Press Enter** or click the **Send 📤** button
3. **Wait for AstroBot** to respond (watch the ⏳ loading indicator)
4. **Copy any message** by clicking the 📋 button next to it

### Supported Commands

#### General Questions
```
"Explain quantum computing"
"What is artificial intelligence?"
"Tell me about machine learning"
```

#### Weather Queries
```
"What's the weather in London?"
"Weather in Tokyo"
"Is it raining in New York?"
```

#### Creative Tasks
```
"Write a Python function to reverse a string"
"Create a haiku about technology"
"Generate 5 startup ideas"
```

---

## 🎨 GUI Features

### Message Display
- **👤 User Messages** - Displayed on the right in cyan (#00D9FF)
- **🤖 AstroBot Messages** - Displayed on the left in neon green (#00FF41)
- **Color-Coded Frames** - User (dark blue), AI (darker blue)
- **Rounded Corners** - Modern, sleek appearance

### Status Indicators
- **⏳ Thinking...** - AI is processing your request
- **✅ Copied!** - Message successfully copied to clipboard
- **❌ Copy Failed** - Error copying message

### Input Area
- **Text Entry Field** - Type your message here (450 pixels wide by default)
- **Send Button** - Submit your message (with hover effects)
- **Status Label** - Real-time feedback about operations

---

## 🔧 Configuration

### Adjusting Window Size

Open `Astrobot.py` and modify this line:

```python
self.window.geometry("1000x700")  # Width x Height in pixels
```

### Changing Theme Colors

Modify the color values in the code:

```python
text_color="#00D9FF"      # Cyan for user messages
text_color="#00FF41"      # Green for AI messages
fg_color="#1a1a2e"        # Header background
```

### Adjusting Font Sizes

```python
self.header_font = ("Segoe UI", 16, "bold")    # Title font
self.message_font = ("Segoe UI", 10)           # Message font
self.status_font = ("Segoe UI", 9)             # Status font
```

---

## ⚙️ How It Works

### Architecture Overview

```
┌─────────────────────────────────────────────────────┐
│                   AstroBot Application               │
├─────────────────────────────────────────────────────┤
│                                                      │
│  ┌────────────────────────────────────────────┐    │
│  │         GUI Layer (CustomTkinter)          │    │
│  │  - Header Frame                            │    │
│  │  - Chat Display (Scrollable)               │    │
│  │  - Input Area                              │    │
│  └────────────────────────────────────────────┘    │
│           ↓                         ↓               │
│  ┌──────────────────┐   ┌──────────────────────┐   │
│  │  Threading       │   │  API Integration     │   │
│  │  - Background    │   │  - Google Gemini     │   │
│  │  - Non-blocking  │   │  - Weather (wttr.in) │   │
│  └──────────────────┘   └──────────────────────┘   │
│           ↓                         ↓               │
│  ┌─────────────────────────────────────────────┐   │
│  │        Response Processing & Display        │   │
│  └─────────────────────────────────────────────┘   │
│                                                      │
└─────────────────────────────────────────────────────┘
```

### Message Flow

1. **User Input** → Text entered in input field
2. **Threading** → Message sent to background thread
3. **API Call** → Request sent to Google Gemini
4. **Processing** → Weather enrichment (if weather query)
5. **Response** → AI response received and formatted
6. **Display** → Message displayed in chat area
7. **Clipboard** → Ready to copy with one click

---

## 🐛 Troubleshooting

### Issue: "ModuleNotFoundError: No module named 'customtkinter'"

**Solution:**
```bash
pip install --upgrade customtkinter
```

### Issue: "Invalid API Key" Error

**Solution:**
1. Verify your API key is correct
2. Check you copied it completely (no extra spaces)
3. Generate a new key at [Google AI Studio](https://ai.google.dev/)

### Issue: GUI Freezes When Waiting for Response

**Solution:**
This shouldn't happen! AstroBot uses threading. If it does:
1. Close the app
2. Reinstall: `pip install --upgrade google-genai`
3. Restart the application

### Issue: Weather Data Not Loading

**Solution:**
- Check your internet connection
- The weather API (wttr.in) might be temporarily down
- AstroBot will still work—just without weather enrichment

### Issue: Can't Copy Messages

**Solution:**
```bash
pip install --upgrade pyperclip
```

---

## 📚 API Reference

### Google Gemini Models

AstroBot uses the latest Gemini models for optimal performance:

| Model | Speed | Quality | Cost |
|-------|-------|---------|------|
| gemini-2.0-flash | ⚡ Very Fast | ⭐⭐⭐⭐ | Free (limited) |
| gemini-pro | ⚡ Fast | ⭐⭐⭐⭐⭐ | Paid |

Current model: **gemini-2.0-flash** (free tier)

### Weather API

**Provider:** wttr.in (free, no API key required)  
**Coverage:** Global  
**Data:** Temperature, conditions, humidity, wind speed

---

## 🌱 Development Journey

### Version 1.0 (Current)
- ✅ Basic AI chatbot functionality
- ✅ Modern dark-themed GUI
- ✅ Real-time weather integration
- ✅ Copy-to-clipboard feature
- ✅ Threading for smooth performance
- ✅ Error handling and user feedback

### Planned Features (v2.0)
- 🔄 Chat history/conversation saving
- 📊 Message statistics dashboard
- 🎨 Customizable themes
- 🔊 Voice input/output support
- 📁 File upload capability
- 🖼️ Image understanding
- 💾 Local conversation database
- ⚙️ Settings panel

---

## 🎓 Learning Outcomes

Building AstroBot taught me:

- **Python GUI Development** — CustomTkinter framework and responsive design
- **Async Programming** — Threading to prevent GUI blocking
- **API Integration** — Working with external APIs (Google Gemini, wttr.in)
- **Error Handling** — Graceful error management and user feedback
- **Software Architecture** — Clean code organization and separation of concerns
- **Git & GitHub** — Version control and collaborative development
- **User Experience** — Designing intuitive interfaces

---

## 🤝 Contributing

I'm open to suggestions and improvements! Here's how you can help:

1. **Report Bugs** — Open an issue with details and screenshots
2. **Suggest Features** — Describe your feature idea
3. **Submit PRs** — Fork, make changes, and submit a pull request
4. **Improve Documentation** — Fix typos or clarify instructions

---

## 📄 License

This project is licensed under the **MIT License** — see the LICENSE file for details.

**In short:** You can use, modify, and distribute this code freely, as long as you include the original license.

---

## 👨‍💻 Author

**Zaeem** (CodewithZaeem-creator)

- 🐙 GitHub: [@CodewithZaeem-creator](https://github.com/CodewithZaeem-creator)
- 📧 Building AI projects and learning every day

---

## 🙏 Acknowledgments

- **Google Gemini API** — For powerful AI capabilities
- **CustomTkinter** — For beautiful modern GUI components
- **wttr.in** — For free weather data
- **Python Community** — For amazing libraries and support

---

## 📞 Support

**Having issues?** Here's how to get help:

1. **Check Troubleshooting Section** — Most common issues are covered above
2. **Review Requirements.txt** — Make sure all dependencies are installed
3. **Open an Issue** — Describe the problem with error messages and screenshots
4. **Read Google Gemini Docs** — For API-specific questions: https://ai.google.dev/

---

## 📊 Project Stats

| Metric | Value |
|--------|-------|
| Lines of Code | 450+ |
| Functions | 12 |
| Classes | 1 |
| External APIs | 2 |
| Development Time | 4-6 hours |
| First Commit | [Date] |

---

## 🚀 Quick Start (TL;DR)

```bash
# 1. Clone
git clone https://github.com/CodewithZaeem-creator/astrobot.git
cd astrobot

# 2. Install
pip install -r requirements.txt

# 3. Configure
# Edit Astrobot.py and add your API key

# 4. Run
python Astrobot.py
```

---

## 📝 Changelog

### v1.0 (Current Release)
- Initial release
- Full AI chatbot functionality
- Weather integration
- Clipboard feature
- Modern GUI

---

## ⭐ Show Your Support

If you find AstroBot useful, please:
- ⭐ **Star this repository**
- 🔄 **Share it with others**
- 🐛 **Report bugs** if you find them
- 💡 **Suggest improvements**

Your feedback helps me improve! 🙏

---

