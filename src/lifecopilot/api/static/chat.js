const STORAGE_KEY = "lifecopilot_chat_settings";

const els = {
  messages: document.getElementById("messages"),
  input: document.getElementById("message-input"),
  sendBtn: document.getElementById("send-btn"),
  settingsBtn: document.getElementById("settings-btn"),
  graphBtn: document.getElementById("graph-btn"),
  newChatBtn: document.getElementById("new-chat-btn"),
  newChatSidebar: document.getElementById("new-chat-sidebar"),
  sessionList: document.getElementById("session-list"),
  sidebarEmpty: document.getElementById("sidebar-empty"),
  sidebar: document.getElementById("sidebar"),
  toggleSidebar: document.getElementById("toggle-sidebar"),
  overlay: document.getElementById("settings-overlay"),
  graphOverlay: document.getElementById("graph-overlay"),
  graphSvg: document.getElementById("graph-svg"),
  closeGraph: document.getElementById("close-graph"),
  refreshGraph: document.getElementById("refresh-graph"),
  graphStatus: document.getElementById("graph-status"),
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
  // 如果文本中没有换行但有一排 - 开头的列表项，按 - 拆分换行
  let t = text.replace(/\r\n/g, "\n");
  if (!t.includes("\n") && t.includes(" - ")) {
    t = t.replace(/ - /g, "\n");
  }
  const normalized = t.replace(/\n{3,}/g, "\n\n").trim();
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
    // ## 标题
    if (line.startsWith("## ")) {
      flushList();
      flushPara();
      parts.push({ type: "h3", html: formatInline(line.slice(3).trim()) });
      continue;
    }
    // - 列表项
    if (line.startsWith("- ")) {
      flushPara();
      listItems.push(line.slice(2).trim());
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
      if (p.type === "h3") return `<h3 class="msg-heading">${p.html}</h3>`;
      if (p.type === "ul" && typeof p.items[0] === "string") {
        return `<ul class="msg-bullets">${p.items.map(i => `<li>${formatInline(i)}</li>`).join("")}</ul>`;
      }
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
  const box = document.createElement("div");
  box.className = "intent-box";
  const list = document.createElement("div");
  list.className = "intent-list";
  items.forEach(q => {
    const chip = document.createElement("button");
    chip.type = "button";
    chip.className = "intent-chip";
    chip.textContent = q;
    chip.addEventListener("click", () => {
      els.input.value = q;
      els.input.style.height = "auto";
      sendMessage();
    });
    list.appendChild(chip);
  });
  box.appendChild(list);
  rootEl.appendChild(box);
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
        if (ev.reply !== undefined) fullReply = ev.reply;
        if (ev.structured?.follow_up) {
          followUps = ev.structured.follow_up;
        }
      }
    });
    finishAssistantStream(streamUi, fullReply || "抱歉，暂时没有获取到回复");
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

// ==================== 知识图谱 ====================

const GRAPH_COLORS = {
  user: "#3b82f6", User: "#3b82f6",
  hub: "#64748b", Category: "#64748b",
  Emotion: "#f59e0b", 情绪: "#f59e0b",
  Preference: "#10b981", 偏好: "#10b981",
  Name: "#8b5cf6", 姓名: "#8b5cf6",
  Age: "#ec4899", 年龄: "#ec4899",
  Address: "#14b8a6", 地址: "#14b8a6",
  Work: "#f97316", 工作: "#f97316",
  Health: "#ef4444", 健康: "#ef4444",
  Habit: "#06b6d4", 习惯: "#06b6d4",
  Birthday: "#eab308", 生日: "#eab308",
  Contact: "#a855f7", 联系方式: "#a855f7",
  社交关系: "#0ea5e9",
  Other: "#6b7280",
};

function getGraphColor(type, nodeId) {
  if ((type === "hub" || (nodeId && nodeId.endsWith("_hub"))) && nodeId) {
    const cat = nodeId.replace(/_hub$/, "");
    return GRAPH_COLORS[cat] || GRAPH_COLORS.hub;
  }
  return GRAPH_COLORS[type] || GRAPH_COLORS.Other;
}

function getNodeRadius(n, hubIds) {
  if (n.id === "user") return n.size || 26;
  if (hubIds.has(n.id) || n.type === "hub") return n.size || 20;
  return n.size || 14;
}

function truncateLabel(text, max = 14) {
  if (!text) return "";
  return text.length > max ? text.slice(0, max) + "…" : text;
}

/** 分组树形布局：每个 user 直连分支占一列，hub 子节点只在列内展开 */
function layoutGraphTree(nodes, edges, viewW) {
  const hubIds = new Set(
    nodes.filter((n) => n.id.endsWith("_hub") || n.type === "hub").map((n) => n.id),
  );
  const nodeMap = Object.fromEntries(nodes.map((n) => [n.id, n]));
  const hubChildren = {};
  const userBranches = [];

  for (const e of edges) {
    if (e.source === "user") {
      userBranches.push({ id: e.target, relation: e.relation });
    } else if (hubIds.has(e.target) && e.source !== "user") {
      (hubChildren[e.target] ||= []).push(e.source);
    }
  }

  const CHILD_GAP = 108;
  const BRANCH_GAP = 48;
  const branchWidths = userBranches.map(({ id }) => {
    const kids = hubChildren[id] || [];
    return Math.max(120, kids.length * CHILD_GAP);
  });
  const contentW = Math.max(
    viewW,
    branchWidths.reduce((s, bw) => s + bw, 0) + Math.max(0, userBranches.length - 1) * BRANCH_GAP + 80,
  );

  const user = nodeMap.user;
  if (user) {
    user.x = contentW / 2;
    user.y = 72;
  }

  const L2_Y = 190;
  const L3_Y = 320;
  let x = (contentW - branchWidths.reduce((s, bw) => s + bw, 0) - Math.max(0, userBranches.length - 1) * BRANCH_GAP) / 2;

  for (let i = 0; i < userBranches.length; i++) {
    const { id } = userBranches[i];
    const bw = branchWidths[i];
    const cx = x + bw / 2;
    const branch = nodeMap[id];
    if (!branch) continue;

    branch.x = cx;
    branch.y = L2_Y;

    const kids = hubChildren[id] || [];
    if (kids.length) {
      const span = Math.max(CHILD_GAP, (kids.length - 1) * CHILD_GAP);
      const startX = cx - span / 2;
      kids.forEach((kidId, ki) => {
        const kn = nodeMap[kidId];
        if (!kn) return;
        kn.x = kids.length === 1 ? cx : startX + ki * (span / Math.max(kids.length - 1, 1));
        kn.y = L3_Y;
      });
    }
    x += bw + BRANCH_GAP;
  }

  const contentH = userBranches.some(({ id }) => (hubChildren[id] || []).length) ? 400 : 280;
  return { contentW, contentH, hubIds };
}

function graphEdgePath(src, tgt) {
  const dy = tgt.y - src.y;
  const cpY = src.y + dy * 0.55;
  return `M ${src.x} ${src.y} C ${src.x} ${cpY}, ${tgt.x} ${cpY}, ${tgt.x} ${tgt.y}`;
}

function graphEdgeMidpoint(src, tgt) {
  const cpY = src.y + (tgt.y - src.y) * 0.55;
  const p0 = src, p1 = { x: src.x, y: cpY }, p2 = { x: tgt.x, y: cpY }, p3 = tgt;
  const t = 0.5, u = 1 - t;
  return {
    x: u ** 3 * p0.x + 3 * u ** 2 * t * p1.x + 3 * u * t ** 2 * p2.x + t ** 3 * p3.x,
    y: u ** 3 * p0.y + 3 * u ** 2 * t * p1.y + 3 * u * t ** 2 * p2.y + t ** 3 * p3.y,
  };
}

function getEdgeColor(e, src, tgt, hubIds) {
  if (e.source === "user") {
    return getGraphColor(hubIds.has(e.target) ? "hub" : tgt.type, e.target);
  }
  return getGraphColor(src.type, src.id);
}

function setEdgeHighlight(eg, active) {
  const path = eg.querySelector(".graph-edge-path");
  const lbl = eg.querySelector(".graph-edge-label");
  if (path) {
    path.setAttribute("opacity", active ? "0.95" : "0.35");
    path.setAttribute("stroke-width", active ? "2.2" : "1.6");
  }
  if (lbl) lbl.setAttribute("opacity", active ? "1" : "0");
}

/* 图谱缩放状态 */
let _graphZoom = { scale: 1, tx: 0, ty: 0 };

function renderGraph(data) {
  const svg = els.graphSvg;
  const rect = svg.parentElement.getBoundingClientRect();
  const w = rect.width || 600;
  svg.innerHTML = "";
  _graphZoom = { scale: 1, tx: 0, ty: 0 };

  if (!data?.nodes?.length) {
    svg.setAttribute("viewBox", `0 0 ${w} 500`);
    svg.innerHTML = `<text x="${w / 2}" y="250" text-anchor="middle" fill="#8b9cb3" font-size="14">暂无数据</text>`;
    return;
  }

  const nodes = data.nodes.map((n) => ({ ...n, x: 0, y: 0 }));
  const { contentW, contentH, hubIds } = layoutGraphTree(nodes, data.edges || [], w);
  svg.setAttribute("viewBox", `0 0 ${contentW} ${contentH}`);

  const defs = document.createElementNS("http://www.w3.org/2000/svg", "defs");
  defs.innerHTML = `
    <filter id="graph-glow" x="-50%" y="-50%" width="200%" height="200%">
      <feGaussianBlur stdDeviation="3" result="blur"/>
      <feMerge><feMergeNode in="blur"/><feMergeNode in="SourceGraphic"/></feMerge>
    </filter>`;
  svg.appendChild(defs);

  const g = document.createElementNS("http://www.w3.org/2000/svg", "g");
  const edgeMap = {};

  for (const e of data.edges || []) {
    const src = nodes.find((n) => n.id === e.source);
    const tgt = nodes.find((n) => n.id === e.target);
    if (!src || !tgt) continue;

    const eg = document.createElementNS("http://www.w3.org/2000/svg", "g");
    eg.dataset.source = e.source;
    eg.dataset.target = e.target;
    eg.dataset.relation = e.relation || "";

    const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
    path.setAttribute("d", graphEdgePath(src, tgt));
    path.setAttribute("fill", "none");
    path.setAttribute("stroke", getEdgeColor(e, src, tgt, hubIds));
    path.setAttribute("stroke-width", "1.6");
    path.setAttribute("opacity", "0.35");
    path.setAttribute("class", "graph-edge-path");
    eg.appendChild(path);

    const hideLabel = e.relation === "属于";
    if (!hideLabel && e.relation) {
      const mid = graphEdgeMidpoint(src, tgt);
      const lbl = document.createElementNS("http://www.w3.org/2000/svg", "text");
      lbl.setAttribute("x", mid.x);
      lbl.setAttribute("y", mid.y - 6);
      lbl.setAttribute("text-anchor", "middle");
      lbl.setAttribute("fill", "#cbd5e1");
      lbl.setAttribute("font-size", "10");
      lbl.setAttribute("opacity", "0");
      lbl.setAttribute("class", "graph-edge-label");
      lbl.textContent = e.relation;
      eg.appendChild(lbl);
    }

    g.appendChild(eg);
    (edgeMap[e.target] ||= []).push(eg);
    (edgeMap[e.source] ||= []).push(eg);
  }

  for (const n of nodes) {
    const r = getNodeRadius(n, hubIds);
    const color = getGraphColor(n.type, n.id);
    const isUser = n.id === "user";
    const isHub = hubIds.has(n.id) || n.type === "hub";

    const ng = document.createElementNS("http://www.w3.org/2000/svg", "g");
    ng.dataset.nodeId = n.id;
    ng.style.cursor = "pointer";

    const glow = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    glow.setAttribute("cx", n.x);
    glow.setAttribute("cy", n.y);
    glow.setAttribute("r", r + 6);
    glow.setAttribute("fill", color);
    glow.setAttribute("opacity", "0");
    glow.setAttribute("class", "graph-node-glow");
    ng.appendChild(glow);

    const ring = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    ring.setAttribute("cx", n.x);
    ring.setAttribute("cy", n.y);
    ring.setAttribute("r", r + 3);
    ring.setAttribute("fill", "none");
    ring.setAttribute("stroke", color);
    ring.setAttribute("stroke-width", isUser ? 2.5 : isHub ? 2 : 1.5);
    ring.setAttribute("opacity", isUser ? 0.55 : isHub ? 0.45 : 0.25);
    ng.appendChild(ring);

    const circle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    circle.setAttribute("cx", n.x);
    circle.setAttribute("cy", n.y);
    circle.setAttribute("r", r);
    circle.setAttribute("fill", color);
    circle.setAttribute("opacity", n.opacity ?? (isHub ? 0.75 : 0.9));
    ng.appendChild(circle);

    const title = document.createElementNS("http://www.w3.org/2000/svg", "title");
    title.textContent = `${n.type}: ${n.label}${n.time ? `\n${n.time}` : ""}`;
    circle.appendChild(title);

    const label = truncateLabel(n.label, isHub ? 10 : 14);
    const labelW = Math.max(label.length * 7 + 16, 40);
    const labelY = n.y + r + 18;

    const pill = document.createElementNS("http://www.w3.org/2000/svg", "rect");
    pill.setAttribute("x", n.x - labelW / 2);
    pill.setAttribute("y", labelY - 12);
    pill.setAttribute("width", labelW);
    pill.setAttribute("height", 20);
    pill.setAttribute("rx", 6);
    pill.setAttribute("fill", "#1a2332");
    pill.setAttribute("stroke", "#2d3a4f");
    pill.setAttribute("opacity", "0.85");
    pill.setAttribute("class", "graph-node-pill");
    ng.appendChild(pill);

    const text = document.createElementNS("http://www.w3.org/2000/svg", "text");
    text.setAttribute("x", n.x);
    text.setAttribute("y", labelY + 2);
    text.setAttribute("text-anchor", "middle");
    text.setAttribute("fill", "#e7ecf3");
    text.setAttribute("font-size", isUser ? "12" : "11");
    text.setAttribute("font-weight", isUser || isHub ? "600" : "400");
    text.textContent = label;
    ng.appendChild(text);

    ng.addEventListener("mouseenter", () => {
      glow.setAttribute("opacity", "0.22");
      ring.setAttribute("opacity", "0.9");
      pill.setAttribute("stroke", color);
      (edgeMap[n.id] || []).forEach((eg) => setEdgeHighlight(eg, true));
    });
    ng.addEventListener("mouseleave", () => {
      glow.setAttribute("opacity", "0");
      ring.setAttribute("opacity", isUser ? "0.55" : isHub ? "0.45" : "0.25");
      pill.setAttribute("stroke", "#2d3a4f");
      (edgeMap[n.id] || []).forEach((eg) => setEdgeHighlight(eg, false));
    });

    g.appendChild(ng);
  }

  svg.appendChild(g);
  applyGraphTransform(svg, g);

  // ---- 缩放/平移事件 ----
  let isPanning = false, startX, startY, startTx, startTy;

  svg.onwheel = (e) => {
    e.preventDefault();
    const rect2 = svg.getBoundingClientRect();
    const mx = e.clientX - rect2.left;
    const my = e.clientY - rect2.top;
    const factor = e.deltaY < 0 ? 1.12 : 0.88;
    const ns = Math.max(0.3, Math.min(5, _graphZoom.scale * factor));
    // 以鼠标位置为中心缩放
    _graphZoom.tx = mx - (mx - _graphZoom.tx) * (ns / _graphZoom.scale);
    _graphZoom.ty = my - (my - _graphZoom.ty) * (ns / _graphZoom.scale);
    _graphZoom.scale = ns;
    applyGraphTransform(svg, g);
  };

  svg.onmousedown = (e) => {
    if (e.button !== 0) return;
    isPanning = true;
    startX = e.clientX; startY = e.clientY;
    startTx = _graphZoom.tx; startTy = _graphZoom.ty;
    svg.style.cursor = "grabbing";
    e.preventDefault();
  };

  window.onmousemove = (e) => {
    if (!isPanning) return;
    _graphZoom.tx = startTx + (e.clientX - startX);
    _graphZoom.ty = startTy + (e.clientY - startY);
    applyGraphTransform(svg, g);
  };

  window.onmouseup = () => {
    if (isPanning) {
      isPanning = false;
      svg.style.cursor = "grab";
    }
  };

  // 双击重置缩放
  svg.ondblclick = () => {
    _graphZoom = { scale: 1, tx: 0, ty: 0 };
    applyGraphTransform(svg, g);
  };

  svg.style.cursor = "grab";
}

function applyGraphTransform(svg, g) {
  const { scale, tx, ty } = _graphZoom;
  g.setAttribute("transform", `translate(${tx},${ty}) scale(${scale})`);
}

async function loadGraph(isRefresh = false) {
  if (!state.apiKey) { console.warn("loadGraph: no apiKey"); return; }
  try {
    if (isRefresh) {
      if (els.graphStatus) {
        els.graphStatus.className = "graph-status loading";
        els.graphStatus.innerHTML = "";
      }
      const rebuildUrl = `${state.apiPrefix}/memory/graph/rebuild?user_id=${encodeURIComponent(state.userId)}`;
      await fetch(rebuildUrl, { method: "POST", headers: headers() });
    }
    const url = `${state.apiPrefix}/memory/graph?user_id=${encodeURIComponent(state.userId)}`;
    const res = await fetch(url, { headers: headers() });
    if (!res.ok) { console.warn("loadGraph response:", res.status); return; }
    const data = await res.json();
    renderGraph(data);
    if (isRefresh && els.graphStatus) {
      els.graphStatus.className = "graph-status done";
      els.graphStatus.textContent = "✓ 刷新完成";
      setTimeout(() => { els.graphStatus.textContent = ""; els.graphStatus.className = "graph-status"; }, 2000);
    }
  } catch (e) {
    console.error("loadGraph error:", e);
    if (isRefresh && els.graphStatus) {
      els.graphStatus.textContent = "✗ 刷新失败";
      els.graphStatus.className = "graph-status error";
    }
  }
}

function openGraph() {
  els.graphOverlay.classList.add("open");
  loadGraph(true);
}

function closeGraph() {
  els.graphOverlay.classList.remove("open");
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
els.graphBtn.addEventListener("click", openGraph);
els.closeGraph.addEventListener("click", closeGraph);
els.refreshGraph.addEventListener("click", () => loadGraph(true));
els.graphOverlay.addEventListener("click", (e) => {
  if (e.target === els.graphOverlay) closeGraph();
});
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
