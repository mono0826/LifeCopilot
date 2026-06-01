const STORAGE_KEY = "lifecopilot_chat_settings";

const els = {
  messages: document.getElementById("messages"),
  input: document.getElementById("message-input"),
  sendBtn: document.getElementById("send-btn"),
  settingsBtn: document.getElementById("settings-btn"),
  newChatBtn: document.getElementById("new-chat-btn"),
  newChatSidebar: document.getElementById("new-chat-sidebar"),
  sessionList: document.getElementById("session-list"),
  sidebarEmpty: document.getElementById("sidebar-empty"),
  sidebar: document.getElementById("sidebar"),
  toggleSidebar: document.getElementById("toggle-sidebar"),
  overlay: document.getElementById("settings-overlay"),
  apiKeyInput: document.getElementById("api-key"),
  userIdInput: document.getElementById("user-id"),
  saveSettingsBtn: document.getElementById("save-settings"),
  cancelSettingsBtn: document.getElementById("cancel-settings"),
};

let state = {
  sessionId: localStorage.getItem("lifecopilot_session_id") || null,
  apiPrefix: "/api/v1",
  apiKey: "",
  userId: "default",
  sending: false,
};

function headers() {
  return { "Content-Type": "application/json", "X-API-Key": state.apiKey };
}

function loadSettings() {
  try {
    const s = JSON.parse(localStorage.getItem(STORAGE_KEY) || "{}");
    state.apiKey = s.apiKey || "";
    state.userId = s.userId || "default";
  } catch (_) {}
  els.apiKeyInput.value = state.apiKey;
  els.userIdInput.value = state.userId;
}

function saveSettings() {
  state.apiKey = els.apiKeyInput.value.trim();
  state.userId = els.userIdInput.value.trim() || "default";
  localStorage.setItem(STORAGE_KEY, JSON.stringify({ apiKey: state.apiKey, userId: state.userId }));
  closeSettings();
  loadSessionList();
}

function showWelcome() {
  els.messages.innerHTML = `
    <div class="welcome">
      <h2>LifeCopilot 生活助手</h2>
      <p>输入消息开始对话。Enter 发送，Shift+Enter 换行。</p>
    </div>`;
}

function escapeHtml(t) {
  const d = document.createElement("div");
  d.textContent = t;
  return d.innerHTML;
}

/** 行内 **粗体** */
function formatInline(text) {
  const escaped = escapeHtml(text);
  return escaped.replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>");
}

/**
 * 将助手回复格式化为 HTML：emoji 列表固定图标列宽、段落统一间距。
 */
function formatMessageHtml(text) {
  if (!text) return "";
  const normalized = text.replace(/\r\n/g, "\n").replace(/\n{3,}/g, "\n\n").trim();
  const lines = normalized.split("\n");
  const listItemRe =
    /^([\p{Extended_Pictographic}\u2600-\u27BF][\uFE0F\u200D]*)\s*\*\*(.+?)\*\*[：:]\s*(.*)$/u;

  const parts = [];
  let listItems = [];
  let paraLines = [];

  const flushPara = () => {
    if (!paraLines.length) return;
    parts.push({ type: "p", html: formatInline(paraLines.join(" ")) });
    paraLines = [];
  };
  const flushList = () => {
    if (!listItems.length) return;
    parts.push({ type: "ul", items: listItems });
    listItems = [];
  };

  for (const raw of lines) {
    const line = raw.trim();
    if (!line) {
      flushList();
      flushPara();
      continue;
    }
    const m = line.match(listItemRe);
    if (m) {
      flushPara();
      listItems.push({ icon: m[1], title: m[2], desc: m[3] });
    } else {
      flushList();
      paraLines.push(line);
    }
  }
  flushList();
  flushPara();

  return parts
    .map((p) => {
      if (p.type === "p") return `<p class="msg-para">${p.html}</p>`;
      const items = p.items
        .map(
          (it) =>
            `<li class="msg-list-item">` +
            `<span class="msg-list-icon" aria-hidden="true">${escapeHtml(it.icon)}</span>` +
            `<span class="msg-list-body"><strong>${escapeHtml(it.title)}</strong>：${formatInline(it.desc)}</span>` +
            `</li>`
        )
        .join("");
      return `<ul class="msg-list">${items}</ul>`;
    })
    .join("");
}

function setBubbleContent(bubbleEl, text) {
  bubbleEl.innerHTML = formatMessageHtml(text);
}

function renderMessages(messages) {
  els.messages.innerHTML = "";
  if (!messages?.length) {
    showWelcome();
    return;
  }
  for (const m of messages) {
    const role = m.role === "user" ? "user" : "assistant";
    const div = document.createElement("div");
    div.className = `msg ${role}`;
    div.innerHTML = `<div class="avatar">${role === "user" ? "我" : "AI"}</div><div class="bubble"></div>`;
    setBubbleContent(div.querySelector(".bubble"), m.content);
    els.messages.appendChild(div);
  }
  els.messages.scrollTop = els.messages.scrollHeight;
}

function appendMessage(role, content, extra = "") {
  els.messages.querySelector(".welcome")?.remove();
  const div = document.createElement("div");
  div.className = `msg ${role} ${extra}`.trim();
  div.innerHTML = `<div class="avatar">${role === "user" ? "我" : "AI"}</div><div class="bubble"></div>`;
  setBubbleContent(div.querySelector(".bubble"), content);
  els.messages.appendChild(div);
  els.messages.scrollTop = els.messages.scrollHeight;
  return div;
}

function beginAssistantStream() {
  els.messages.querySelector(".welcome")?.remove();
  const div = document.createElement("div");
  div.className = "msg assistant streaming";
  div.innerHTML = `
    <div class="avatar">AI</div>
    <div class="bubble stream-bubble">
      <div class="stream-thinking">
        <span class="stream-status">思考中</span>
        <span class="stream-dots" aria-hidden="true"><i></i><i></i><i></i></span>
      </div>
      <div class="stream-reply" hidden>
        <span class="stream-text"></span><span class="stream-cursor" hidden aria-hidden="true"></span>
      </div>
    </div>`;
  els.messages.appendChild(div);
  els.messages.scrollTop = els.messages.scrollHeight;
  return {
    root: div,
    thinkingEl: div.querySelector(".stream-thinking"),
    replyEl: div.querySelector(".stream-reply"),
    statusEl: div.querySelector(".stream-status"),
    textEl: div.querySelector(".stream-text"),
    cursorEl: div.querySelector(".stream-cursor"),
  };
}

function showStreamReply(ui) {
  if (ui.thinkingEl) ui.thinkingEl.hidden = true;
  if (ui.replyEl) ui.replyEl.hidden = false;
  if (ui.cursorEl) {
    ui.cursorEl.hidden = false;
    ui.cursorEl.textContent = "▍";
  }
}

function updateAssistantStream(ui, { status, token }) {
  if (status && ui.statusEl && ui.thinkingEl && !ui.thinkingEl.hidden) {
    const label = status.replace(/…+$/, "").trim();
    ui.statusEl.textContent = label;
  }
  if (token && ui.textEl) {
    showStreamReply(ui);
    ui.textEl.textContent += token;
  }
  els.messages.scrollTop = els.messages.scrollHeight;
}

function finishAssistantStream(ui, fullText, isError = false) {
  if (ui.cursorEl) ui.cursorEl.remove();
  if (ui.thinkingEl) ui.thinkingEl.remove();
  if (ui.replyEl) ui.replyEl.remove();
  const bubble = ui.root?.querySelector(".bubble");
  if (bubble) {
    if (isError) {
      bubble.textContent = fullText;
    } else {
      setBubbleContent(bubble, fullText);
    }
  }
  if (isError) ui.root.classList.add("error");
  ui.root.classList.remove("streaming");
}

async function consumeSseStream(response, onEvent) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const blocks = buffer.split("\n\n");
    buffer = blocks.pop() || "";
    for (const block of blocks) {
      const line = block.split("\n").find((l) => l.startsWith("data:"));
      if (!line) continue;
      const json = line.slice(5).trim();
      if (!json) continue;
      try {
        onEvent(JSON.parse(json));
      } catch (_) {}
    }
  }
}

function renderFollowUps(rootEl, items) {
  if (!rootEl || !items?.length) return;
  const container = document.createElement("div");
  container.className = "follow-ups";
  container.innerHTML = items.map(q =>
    `<button type="button" class="follow-up-chip" data-text="${escapeHtml(q)}">${escapeHtml(q)}</button>`
  ).join("");
  container.addEventListener("click", (e) => {
    const btn = e.target.closest(".follow-up-chip");
    if (btn && btn.dataset.text) {
      els.input.value = btn.dataset.text;
      els.input.style.height = "auto";
      els.input.focus();
    }
  });
  rootEl.appendChild(container);
}

function setLoading(on) {
  document.getElementById("loading-msg")?.remove();
  if (!on) return;
  els.messages.querySelector(".welcome")?.remove();
  const div = document.createElement("div");
  div.className = "msg assistant loading";
  div.id = "loading-msg";
  div.innerHTML = `<div class="avatar">AI</div><div class="bubble">思考中…</div>`;
  els.messages.appendChild(div);
  els.messages.scrollTop = els.messages.scrollHeight;
}

function formatTime(iso) {
  try {
    const d = new Date(iso);
    const n = new Date();
    const same = d.toDateString() === n.toDateString();
    return same
      ? d.toLocaleTimeString("zh-CN", { hour: "2-digit", minute: "2-digit" })
      : d.toLocaleDateString("zh-CN", { month: "short", day: "numeric" });
  } catch (_) {
    return "";
  }
}

function highlightSession() {
  els.sessionList.querySelectorAll(".session-item").forEach((el) => {
    el.classList.toggle("active", el.dataset.id === state.sessionId);
  });
}

async function bootstrap() {
  try {
    const res = await fetch(`${state.apiPrefix}/ui/bootstrap`);
    if (!res.ok) return;
    const data = await res.json();
    if (data.api_prefix) state.apiPrefix = data.api_prefix;
    if (data.api_key && !state.apiKey) {
      state.apiKey = data.api_key;
      els.apiKeyInput.value = state.apiKey;
      localStorage.setItem(STORAGE_KEY, JSON.stringify({ apiKey: state.apiKey, userId: state.userId }));
    }
  } catch (_) {}
}

async function loadSessionList() {
  if (!state.apiKey) {
    els.sessionList.innerHTML = "";
    els.sidebarEmpty.classList.add("visible");
    return;
  }
  try {
    const url = `${state.apiPrefix}/session?user_id=${encodeURIComponent(state.userId)}`;
    const res = await fetch(url, { headers: headers() });
    if (!res.ok) return;
    const sessions = (await res.json()).sessions || [];
    els.sidebarEmpty.classList.toggle("visible", sessions.length === 0);
    els.sessionList.innerHTML = sessions
      .map(
        (s) => `
      <li class="session-item ${s.session_id === state.sessionId ? "active" : ""}" data-id="${s.session_id}">
        <div class="session-item-body">
          <div class="session-item-preview">${escapeHtml(s.preview || "新对话")}</div>
          <div class="session-item-meta">${s.message_count} 条 · ${formatTime(s.updated_at)}</div>
        </div>
        <button type="button" class="session-item-delete" data-id="${s.session_id}">×</button>
      </li>`
      )
      .join("");
  } catch (_) {}
}

async function loadSessionHistory(sessionId) {
  if (!state.apiKey || !sessionId) return;
  try {
    const res = await fetch(`${state.apiPrefix}/session/${sessionId}`, { headers: headers() });
    if (res.status === 404) {
      state.sessionId = null;
      localStorage.removeItem("lifecopilot_session_id");
      showWelcome();
      return;
    }
    if (!res.ok) return;
    const data = await res.json();
    state.sessionId = data.session_id;
    localStorage.setItem("lifecopilot_session_id", state.sessionId);
    renderMessages(data.messages);
    highlightSession();
  } catch (_) {}
}

async function selectSession(id) {
  if (id === state.sessionId) return;
  state.sessionId = id;
  localStorage.setItem("lifecopilot_session_id", id);
  await loadSessionHistory(id);
  els.sidebar?.classList.remove("open");
}

async function deleteSession(id, e) {
  e.stopPropagation();
  if (!confirm("删除该对话？")) return;
  await fetch(`${state.apiPrefix}/session/${id}`, { method: "DELETE", headers: headers() });
  if (state.sessionId === id) newChat();
  await loadSessionList();
}

async function sendMessage() {
  const text = els.input.value.trim();
  if (!text || state.sending) return;
  if (!state.apiKey) {
    openSettings();
    appendMessage("assistant", "请先填写 API Key。", "error");
    return;
  }

  appendMessage("user", text);
  els.input.value = "";
  els.input.style.height = "auto";
  state.sending = true;
  els.sendBtn.disabled = true;

  const body = { message: text, user_id: state.userId };
  if (state.sessionId) body.session_id = state.sessionId;

  const streamUi = beginAssistantStream();
  let fullReply = "";
  let followUps = null;

  try {
    const res = await fetch(`${state.apiPrefix}/chat/stream`, {
      method: "POST",
      headers: headers(),
      body: JSON.stringify(body),
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      finishAssistantStream(streamUi, `请求失败：${err.detail || res.statusText}`, true);
      return;
    }
    await consumeSseStream(res, (ev) => {
      if (ev.type === "session" && ev.session_id) {
        state.sessionId = ev.session_id;
        localStorage.setItem("lifecopilot_session_id", state.sessionId);
      } else if (ev.type === "status" && ev.content) {
        updateAssistantStream(streamUi, { status: ev.content });
      } else if (ev.type === "token" && ev.content) {
        fullReply += ev.content;
        updateAssistantStream(streamUi, { token: ev.content });
      } else if (ev.type === "done") {
        if (ev.session_id) {
          state.sessionId = ev.session_id;
          localStorage.setItem("lifecopilot_session_id", state.sessionId);
        }
        if (ev.reply) fullReply = ev.reply;
        if (ev.structured?.follow_up) {
          followUps = ev.structured.follow_up;
        }
      }
    });
    finishAssistantStream(streamUi, fullReply || "(空回复)");
    if (followUps?.length) {
      renderFollowUps(streamUi.root, followUps);
    }
    await loadSessionList();
    highlightSession();
  } catch (e) {
    finishAssistantStream(streamUi, `网络错误：${e.message}`, true);
  } finally {
    state.sending = false;
    els.sendBtn.disabled = false;
    els.input.focus();
  }
}

function newChat() {
  state.sessionId = null;
  localStorage.removeItem("lifecopilot_session_id");
  showWelcome();
  highlightSession();
}

function openSettings() {
  els.overlay.classList.add("open");
}
function closeSettings() {
  els.overlay.classList.remove("open");
}

els.sendBtn.addEventListener("click", sendMessage);
els.input.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey) {
    e.preventDefault();
    sendMessage();
  }
});
els.input.addEventListener("input", () => {
  els.input.style.height = "auto";
  els.input.style.height = Math.min(els.input.scrollHeight, 140) + "px";
});
els.settingsBtn.addEventListener("click", openSettings);
els.newChatBtn.addEventListener("click", newChat);
els.newChatSidebar?.addEventListener("click", newChat);
els.saveSettingsBtn.addEventListener("click", saveSettings);
els.cancelSettingsBtn.addEventListener("click", closeSettings);
els.toggleSidebar?.addEventListener("click", () => els.sidebar?.classList.toggle("open"));
els.overlay.addEventListener("click", (e) => {
  if (e.target === els.overlay) closeSettings();
});
els.sessionList.addEventListener("click", (e) => {
  const del = e.target.closest(".session-item-delete");
  if (del) return deleteSession(del.dataset.id, e);
  const item = e.target.closest(".session-item");
  if (item?.dataset.id) selectSession(item.dataset.id);
});

async function init() {
  loadSettings();
  await bootstrap();
  if (state.apiKey) {
    await loadSessionList();
    if (state.sessionId) await loadSessionHistory(state.sessionId);
  }
  els.input.focus();
}

init();
