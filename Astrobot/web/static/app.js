"use strict";
/* AstroBot web UI — vanilla JS, chats persisted in localStorage. */

const STORAGE_KEY = "astrobot.chats.v1";
const THEME_KEY = "astrobot.theme";
const WEB_KEY = "astrobot.webSearch";

const els = {
  sidebar: document.getElementById("sidebar"),
  scrim: document.getElementById("scrim"),
  sidebarOpen: document.getElementById("sidebarOpen"),
  sidebarClose: document.getElementById("sidebarClose"),
  newChatBtn: document.getElementById("newChatBtn"),
  chatList: document.getElementById("chatList"),
  chatTitle: document.getElementById("chatTitle"),
  messages: document.getElementById("messages"),
  emptyState: document.getElementById("emptyState"),
  chips: document.getElementById("chips"),
  composer: document.getElementById("composer"),
  input: document.getElementById("input"),
  sendBtn: document.getElementById("sendBtn"),
  micBtn: document.getElementById("micBtn"),
  themeBtn: document.getElementById("themeBtn"),
  exportBtn: document.getElementById("exportBtn"),
  webToggle: document.getElementById("webSearchToggle"),
  statusDot: document.getElementById("statusDot"),
  statusText: document.getElementById("statusText"),
  toast: document.getElementById("toast"),
};

/* ---------------- State ---------------- */

let chats = loadChats();
let activeId = chats.length ? chats[0].id : null;
let sending = false;

function loadChats() {
  try {
    const parsed = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
    if (Array.isArray(parsed)) {
      return parsed.filter(
        (c) => c && typeof c.id === "string" && Array.isArray(c.messages)
      );
    }
  } catch (_) { /* corrupted storage -> start fresh */ }
  return [];
}

function saveChats() {
  try {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(chats.slice(0, 50)));
  } catch (_) { /* storage full/unavailable: chat still works in-memory */ }
}

function activeChat() {
  return chats.find((c) => c.id === activeId) || null;
}

function createChat() {
  const chat = {
    id: Date.now().toString(36) + Math.random().toString(36).slice(2, 8),
    title: "New chat",
    messages: [],
    created: Date.now(),
  };
  chats.unshift(chat);
  activeId = chat.id;
  saveChats();
  return chat;
}

/* ---------------- Toast ---------------- */

let toastTimer = null;
function toast(text) {
  els.toast.textContent = text;
  els.toast.hidden = false;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => { els.toast.hidden = true; }, 2200);
}

/* ---------------- Safe markdown-ish rendering ----------------
   Everything is HTML-escaped first; only then do we add our own tags,
   so model/user text can never inject markup. */

function escapeHtml(text) {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function renderInline(text) {
  let out = escapeHtml(text);
  // Inline code first so its contents are not reformatted.
  const codeSpans = [];
  out = out.replace(/`([^`]+)`/g, (_, code) => {
    codeSpans.push("<code>" + code + "</code>");
    return "\u0000" + (codeSpans.length - 1) + "\u0000";
  });
  // [label](https://…) links — http(s) only.
  out = out.replace(
    /\[([^\]]+)\]\((https?:\/\/[^\s)]+)\)/g,
    '<a href="$2" target="_blank" rel="noopener noreferrer">$1</a>'
  );
  // Bare URLs (not already inside an href).
  out = out.replace(
    /(^|[\s(])(https?:\/\/[^\s<)]+)/g,
    '$1<a href="$2" target="_blank" rel="noopener noreferrer">$2</a>'
  );
  out = out.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>");
  out = out.replace(/(^|[^*])\*([^*\n]+)\*/g, "$1<em>$2</em>");
  out = out.replace(/\u0000(\d+)\u0000/g, (_, i) => codeSpans[Number(i)]);
  return out;
}

function renderMarkdown(text) {
  const blocks = [];
  const withoutCode = text.replace(
    /```[a-zA-Z0-9_-]*\n?([\s\S]*?)```/g,
    (_, code) => {
      blocks.push("<pre><code>" + escapeHtml(code.replace(/\n$/, "")) + "</code></pre>");
      return "\u0001" + (blocks.length - 1) + "\u0001";
    }
  );

  const html = [];
  let listType = null;
  const closeList = () => {
    if (listType) { html.push("</" + listType + ">"); listType = null; }
  };

  for (const rawLine of withoutCode.split("\n")) {
    const line = rawLine.trimEnd();
    const codeRef = line.trim().match(/^\u0001(\d+)\u0001$/);
    if (codeRef) {
      closeList();
      html.push(blocks[Number(codeRef[1])]);
      continue;
    }
    if (!line.trim()) { closeList(); continue; }

    const heading = line.match(/^(#{1,4})\s+(.*)$/);
    if (heading) {
      closeList();
      const tag = heading[1].length <= 2 ? "h3" : "h4";
      html.push("<" + tag + ">" + renderInline(heading[2]) + "</" + tag + ">");
      continue;
    }
    const bullet = line.match(/^\s*[-*•]\s+(.*)$/);
    const numbered = line.match(/^\s*\d+[.)]\s+(.*)$/);
    if (bullet || numbered) {
      const type = bullet ? "ul" : "ol";
      if (listType !== type) { closeList(); html.push("<" + type + ">"); listType = type; }
      html.push("<li>" + renderInline((bullet || numbered)[1]) + "</li>");
      continue;
    }
    closeList();
    html.push("<p>" + renderInline(line) + "</p>");
  }
  closeList();
  return html.join("\n");
}

/* ---------------- Rendering ---------------- */

function scrollToBottom() {
  els.messages.scrollTop = els.messages.scrollHeight;
}

function weatherCard(weather) {
  if (!weather) return "";
  const bits = [];
  if (weather.condition) bits.push(escapeHtml(weather.condition));
  if (weather.feels_like_c != null) bits.push("feels like " + escapeHtml(String(weather.feels_like_c)) + "°C");
  if (weather.humidity) bits.push("humidity " + escapeHtml(String(weather.humidity)) + "%");
  if (weather.wind_kmph) {
    bits.push("wind " + escapeHtml(String(weather.wind_kmph)) + " km/h" +
      (weather.wind_dir ? " " + escapeHtml(weather.wind_dir) : ""));
  }
  return (
    '<div class="weather-card">' +
      '<div class="weather-temp">' + escapeHtml(String(weather.temp_c)) + "°C</div>" +
      '<div class="weather-meta"><strong>' + escapeHtml(weather.location || weather.city || "") +
      "</strong><br>" + bits.join(" · ") + "</div>" +
    "</div>"
  );
}

function sourcesList(sources) {
  if (!sources || !sources.length) return "";
  const items = sources
    .filter((s) => s && /^https?:\/\//.test(s.url || ""))
    .map((s) =>
      '<li><a href="' + escapeHtml(s.url) + '" target="_blank" rel="noopener noreferrer">' +
      escapeHtml(s.title || s.url) + "</a></li>")
    .join("");
  if (!items) return "";
  return '<div class="sources"><div class="sources-title">Sources</div><ul>' + items + "</ul></div>";
}

function messageRow(msg) {
  const row = document.createElement("div");
  row.className = "msg-row " + msg.role;

  const avatar = document.createElement("div");
  avatar.className = "avatar";
  avatar.setAttribute("aria-hidden", "true");
  avatar.textContent = msg.role === "user" ? "🧑" : "🤖";

  const wrap = document.createElement("div");
  wrap.className = "bubble-wrap";

  const bubble = document.createElement("div");
  bubble.className = "bubble" + (msg.error ? " error" : "");
  bubble.innerHTML =
    renderMarkdown(msg.content) + weatherCard(msg.weather) + sourcesList(msg.sources);

  const actions = document.createElement("div");
  actions.className = "msg-actions";

  const copyBtn = document.createElement("button");
  copyBtn.type = "button";
  copyBtn.className = "msg-action";
  copyBtn.textContent = "📋 Copy";
  copyBtn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(msg.content);
      toast("Copied to clipboard");
    } catch (_) {
      toast("Copy failed — your browser blocked it");
    }
  });
  actions.appendChild(copyBtn);

  if (msg.role === "assistant" && "speechSynthesis" in window) {
    const speakBtn = document.createElement("button");
    speakBtn.type = "button";
    speakBtn.className = "msg-action";
    speakBtn.textContent = "🔊 Listen";
    speakBtn.addEventListener("click", () => speak(msg.content, speakBtn));
    actions.appendChild(speakBtn);
  }

  wrap.appendChild(bubble);
  wrap.appendChild(actions);
  row.appendChild(avatar);
  row.appendChild(wrap);
  return row;
}

function renderMessages() {
  const chat = activeChat();
  els.messages.querySelectorAll(".msg-row").forEach((n) => n.remove());
  const hasMessages = chat && chat.messages.length > 0;
  els.emptyState.style.display = hasMessages ? "none" : "";
  els.chatTitle.textContent = chat ? chat.title : "New chat";
  if (hasMessages) {
    for (const msg of chat.messages) els.messages.appendChild(messageRow(msg));
  }
  scrollToBottom();
}

function renderChatList() {
  els.chatList.innerHTML = "";
  for (const chat of chats) {
    const item = document.createElement("div");
    item.className = "chat-item" + (chat.id === activeId ? " active" : "");
    item.setAttribute("role", "button");
    item.tabIndex = 0;

    const title = document.createElement("span");
    title.className = "chat-item-title";
    title.textContent = chat.title;
    title.title = chat.title;

    const del = document.createElement("button");
    del.type = "button";
    del.className = "chat-item-delete";
    del.textContent = "🗑";
    del.title = "Delete chat";
    del.setAttribute("aria-label", "Delete chat: " + chat.title);
    del.addEventListener("click", (event) => {
      event.stopPropagation();
      chats = chats.filter((c) => c.id !== chat.id);
      if (activeId === chat.id) activeId = chats.length ? chats[0].id : null;
      saveChats();
      renderChatList();
      renderMessages();
      toast("Chat deleted");
    });

    item.appendChild(title);
    item.appendChild(del);
    const open = () => {
      activeId = chat.id;
      renderChatList();
      renderMessages();
      closeSidebar();
    };
    item.addEventListener("click", open);
    item.addEventListener("keydown", (event) => {
      if (event.key === "Enter" || event.key === " ") { event.preventDefault(); open(); }
    });
    els.chatList.appendChild(item);
  }
}

/* ---------------- Read aloud ---------------- */

function speak(text, btn) {
  if (speechSynthesis.speaking) {
    speechSynthesis.cancel();
    btn.textContent = "🔊 Listen";
    return;
  }
  const plain = text
    .replace(/```[\s\S]*?```/g, " code block omitted. ")
    .replace(/[#>*_`]/g, "")
    .replace(/\[([^\]]+)\]\([^)]+\)/g, "$1");
  const utterance = new SpeechSynthesisUtterance(plain);
  utterance.onend = utterance.onerror = () => { btn.textContent = "🔊 Listen"; };
  btn.textContent = "⏹ Stop";
  speechSynthesis.speak(utterance);
}

/* ---------------- Sending ---------------- */

function setSending(value) {
  sending = value;
  els.sendBtn.disabled = value;
  els.input.disabled = value;
}

function showTyping() {
  const row = document.createElement("div");
  row.className = "msg-row assistant";
  row.id = "typingRow";
  row.innerHTML =
    '<div class="avatar" aria-hidden="true">🤖</div>' +
    '<div class="bubble-wrap"><div class="bubble">' +
    '<span class="typing" aria-label="AstroBot is typing"><span></span><span></span><span></span></span>' +
    "</div></div>";
  els.messages.appendChild(row);
  scrollToBottom();
}

function hideTyping() {
  const row = document.getElementById("typingRow");
  if (row) row.remove();
}

async function sendMessage(text) {
  const message = (text || "").trim();
  if (!message || sending) return;

  let chat = activeChat();
  if (!chat) chat = createChat();

  const history = chat.messages
    .filter((m) => !m.error)
    .slice(-20)
    .map((m) => ({ role: m.role, content: m.content }));

  chat.messages.push({ role: "user", content: message, ts: Date.now() });
  if (chat.title === "New chat") {
    chat.title = message.length > 42 ? message.slice(0, 42) + "…" : message;
  }
  saveChats();
  renderChatList();
  renderMessages();

  setSending(true);
  showTyping();
  try {
    const response = await fetch("/api/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        message,
        history,
        web_search: els.webToggle.checked,
      }),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      throw new Error(data.error || ("Server error (" + response.status + ")"));
    }
    chat.messages.push({
      role: "assistant",
      content: data.reply || "(empty reply)",
      sources: data.sources || [],
      weather: data.weather || null,
      ts: Date.now(),
    });
  } catch (err) {
    chat.messages.push({
      role: "assistant",
      content: "⚠️ " + (err.message || "Something went wrong. Is the server still running?"),
      error: true,
      ts: Date.now(),
    });
  } finally {
    hideTyping();
    setSending(false);
    saveChats();
    renderMessages();
    els.input.focus();
  }
}

/* ---------------- Composer ---------------- */

function autoResize() {
  els.input.style.height = "auto";
  els.input.style.height = Math.min(els.input.scrollHeight, 160) + "px";
}

els.input.addEventListener("input", autoResize);
els.input.addEventListener("keydown", (event) => {
  if (event.key === "Enter" && !event.shiftKey) {
    event.preventDefault();
    els.composer.requestSubmit();
  }
});

els.composer.addEventListener("submit", (event) => {
  event.preventDefault();
  const text = els.input.value;
  els.input.value = "";
  autoResize();
  sendMessage(text);
});

els.chips.addEventListener("click", (event) => {
  const chip = event.target.closest(".chip");
  if (!chip) return;
  if (chip.dataset.web) {
    els.webToggle.checked = true;
    localStorage.setItem(WEB_KEY, "1");
  }
  sendMessage(chip.dataset.prompt);
});

/* ---------------- Sidebar / theme / export ---------------- */

function openSidebar() {
  els.sidebar.classList.add("open");
  els.scrim.hidden = false;
}
function closeSidebar() {
  els.sidebar.classList.remove("open");
  els.scrim.hidden = true;
}
els.sidebarOpen.addEventListener("click", openSidebar);
els.sidebarClose.addEventListener("click", closeSidebar);
els.scrim.addEventListener("click", closeSidebar);

els.newChatBtn.addEventListener("click", () => {
  createChat();
  renderChatList();
  renderMessages();
  closeSidebar();
  els.input.focus();
});

function applyTheme(theme) {
  document.documentElement.dataset.theme = theme;
  els.themeBtn.textContent = theme === "dark" ? "☀️" : "🌙";
  localStorage.setItem(THEME_KEY, theme);
}
els.themeBtn.addEventListener("click", () => {
  applyTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
});

els.exportBtn.addEventListener("click", () => {
  const chat = activeChat();
  if (!chat || !chat.messages.length) {
    toast("Nothing to export yet");
    return;
  }
  const lines = ["# " + chat.title, ""];
  for (const msg of chat.messages) {
    lines.push("## " + (msg.role === "user" ? "You" : "AstroBot"), "", msg.content, "");
    if (msg.sources && msg.sources.length) {
      lines.push("Sources:");
      for (const s of msg.sources) lines.push("- [" + (s.title || s.url) + "](" + s.url + ")");
      lines.push("");
    }
  }
  const blob = new Blob([lines.join("\n")], { type: "text/markdown" });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = "astrobot-chat.md";
  link.click();
  URL.revokeObjectURL(url);
  toast("Chat exported as Markdown");
});

els.webToggle.addEventListener("change", () => {
  localStorage.setItem(WEB_KEY, els.webToggle.checked ? "1" : "0");
  toast(els.webToggle.checked ? "Web search on 🌐" : "Web search off");
});

/* ---------------- Voice input ---------------- */

(function setupVoice() {
  const Recognition = window.SpeechRecognition || window.webkitSpeechRecognition;
  if (!Recognition) {
    els.micBtn.disabled = true;
    els.micBtn.title = "Voice input isn't supported in this browser";
    return;
  }
  const recognition = new Recognition();
  recognition.lang = navigator.language || "en-US";
  recognition.interimResults = false;
  let listening = false;

  recognition.addEventListener("result", (event) => {
    const transcript = event.results[0][0].transcript;
    els.input.value = (els.input.value + " " + transcript).trim();
    autoResize();
    els.input.focus();
  });
  const stop = () => {
    listening = false;
    els.micBtn.classList.remove("recording");
  };
  recognition.addEventListener("end", stop);
  recognition.addEventListener("error", stop);

  els.micBtn.addEventListener("click", () => {
    if (listening) {
      recognition.stop();
      return;
    }
    try {
      recognition.start();
      listening = true;
      els.micBtn.classList.add("recording");
      toast("Listening… speak now 🎤");
    } catch (_) {
      toast("Couldn't start voice input");
    }
  });
})();

/* ---------------- Status & init ---------------- */

async function checkHealth() {
  try {
    const response = await fetch("/api/health");
    const data = await response.json();
    if (data.gemini_configured) {
      els.statusDot.className = "status-dot ok";
      els.statusText.textContent = "Gemini connected · " + data.model;
    } else {
      els.statusDot.className = "status-dot warn";
      els.statusText.textContent = "No Gemini key — weather & web lookup still work";
    }
  } catch (_) {
    els.statusDot.className = "status-dot err";
    els.statusText.textContent = "Server unreachable";
  }
}

applyTheme(localStorage.getItem(THEME_KEY) || "dark");
els.webToggle.checked = localStorage.getItem(WEB_KEY) === "1";
if (!chats.length) createChat();
renderChatList();
renderMessages();
checkHealth();
els.input.focus();
