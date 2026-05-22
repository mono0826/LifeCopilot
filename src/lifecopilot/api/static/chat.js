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
    div.innerHTML = `
      <div class="avatar">${role === "user" ? "我" : "AI"}</div>
      <div class="bubble">${escapeHtml(m.content)}</div>`;
    els.messages.appendChild(div);
  }
  els.messages.scrollTop = els.messages.scrollHeight;
}

function appendMessage(role, content, extra = "") {
  els.messages.querySelector(".welcome")?.remove();
  const div = document.createElement("div");
  div.className = `msg ${role} ${extra}`.trim();
  div.innerHTML = `
    <div class="avatar">${role === "user" ? "我" : "AI"}</div>
    <div class="bubble">${escapeHtml(content)}</div>`;
  els.messages.appendChild(div);
  els.messages.scrollTop = els.messages.scrollHeight;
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
  setLoading(true);

  const body = { message: text, user_id: state.userId };
  if (state.sessionId) body.session_id = state.sessionId;

  try {
    const res = await fetch(`${state.apiPrefix}/chat`, {
      method: "POST",
      headers: headers(),
      body: JSON.stringify(body),
    });
    setLoading(false);
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      appendMessage("assistant", `请求失败：${err.detail || res.statusText}`, "error");
      return;
    }
    const data = await res.json();
    state.sessionId = data.session_id;
    localStorage.setItem("lifecopilot_session_id", state.sessionId);
    appendMessage("assistant", data.reply || "(空回复)");
    await loadSessionList();
    highlightSession();
  } catch (e) {
    setLoading(false);
    appendMessage("assistant", `网络错误：${e.message}`, "error");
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
