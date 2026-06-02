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
  User: "#3b82f6",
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

function getGraphColor(type) {
  return GRAPH_COLORS[type] || GRAPH_COLORS.Other;
}

/* 图谱缩放状态 */
let _graphZoom = { scale: 1, tx: 0, ty: 0 };

function renderGraph(data) {
  const svg = els.graphSvg;
  const rect = svg.parentElement.getBoundingClientRect();
  const w = rect.width || 600;
  const h = 500;
  svg.setAttribute("viewBox", `0 0 ${w} ${h}`);
  svg.innerHTML = "";
  _graphZoom = { scale: 1, tx: 0, ty: 0 };

  if (!data?.nodes?.length) {
    svg.innerHTML = `<text x="${w/2}" y="${h/2}" text-anchor="middle" fill="#8b9cb3" font-size="14">暂无数据</text>`;
    return;
  }

  // 按列布局：每列一个分支（枢纽+子节点 或 单叶子），列间不重叠
  const nodes = data.nodes.map((n) => ({ ...n, x: 0, y: 0 }));
  const edges = data.edges || [];

  const hubIds = new Set(nodes.filter(n => n.id.endsWith("_hub") || n.type === "hub").map(n => n.id));

  // 构建列：每个枢纽一列，每个直连叶子一列
  const hubs = nodes.filter(n => hubIds.has(n.id));
  const leaves = nodes.filter(n => n.id !== "user" && !hubIds.has(n.id));
  const totalCols = hubs.length + leaves.length;
  const colW = Math.max(100, (w - 60) / Math.max(totalCols, 1));
  const contentW = Math.max(w, totalCols * colW + 60);
  svg.setAttribute("viewBox", `0 0 ${contentW} ${h}`);

  const userNode = nodes.find(n => n.id === "user");
  if (userNode) { userNode.x = contentW / 2; userNode.y = 50; }

  let colIdx = 0;
  // 枢纽列：枢纽在第 1 层，子节点在第 2 层
  for (const hn of hubs) {
    const cx = 30 + colIdx * colW + colW / 2;
    hn.x = cx; hn.y = 150;
    const kidEdges = edges.filter(e => e.target === hn.id && e.source !== "user");
    kidEdges.forEach((ke, ki) => {
      const kn = nodes.find(n => n.id === ke.source);
      if (kn) { kn.x = cx + (ki - (kidEdges.length - 1) / 2) * 70; kn.y = 260; }
    });
    colIdx++;
  }
  // 叶子列：叶子在第 2 层
  for (const ln of leaves) {
    const cx = 30 + colIdx * colW + colW / 2;
    ln.x = cx; ln.y = 260;
    colIdx++;
  }

  // 用 <g> 包裹，支持 zoom/pan
  const g = document.createElementNS("http://www.w3.org/2000/svg", "g");

  // 画边（每组用 <g> 包裹，存储 targetId）
  const edgeMap = {};
  for (const e of data.edges || []) {
    const src = nodes.find(n => n.id === e.source);
    const tgt = nodes.find(n => n.id === e.target);
    if (!src || !tgt) continue;
    const eg = document.createElementNS("http://www.w3.org/2000/svg", "g");
    eg.dataset.source = e.source;
    eg.dataset.target = e.target;
    const line = document.createElementNS("http://www.w3.org/2000/svg", "line");
    line.setAttribute("x1", src.x); line.setAttribute("y1", src.y);
    line.setAttribute("x2", tgt.x); line.setAttribute("y2", tgt.y);
    line.setAttribute("stroke", "#2d3a4f");
    line.setAttribute("stroke-width", "1.5");
    line.setAttribute("opacity", "0.65");
    eg.appendChild(line);
    const midX = (src.x + tgt.x) / 2;
    const midY = (src.y + tgt.y) / 2 - 8;
    const lbl = document.createElementNS("http://www.w3.org/2000/svg", "text");
    lbl.setAttribute("x", midX); lbl.setAttribute("y", midY);
    lbl.setAttribute("text-anchor", "middle");
    lbl.setAttribute("fill", "#6b7280");
    lbl.setAttribute("font-size", "10");
    lbl.setAttribute("opacity", "0.65");
    lbl.textContent = e.relation;
    eg.appendChild(lbl);
    g.appendChild(eg);
    // 按 targetId 索引边
    if (!edgeMap[e.target]) edgeMap[e.target] = [];
    edgeMap[e.target].push(eg);
    if (!edgeMap[e.source]) edgeMap[e.source] = [];
    edgeMap[e.source].push(eg);
  }

  // 画节点（每组用 <g> 包裹）
  for (const n of nodes) {
    const r = n.size || 18;
    const ng = document.createElementNS("http://www.w3.org/2000/svg", "g");
    ng.dataset.nodeId = n.id;
    const circle = document.createElementNS("http://www.w3.org/2000/svg", "circle");
    circle.setAttribute("cx", n.x); circle.setAttribute("cy", n.y);
    circle.setAttribute("r", r);
    circle.setAttribute("fill", getGraphColor(n.type));
    circle.setAttribute("opacity", "0.85");
    ng.appendChild(circle);
    const title = document.createElementNS("http://www.w3.org/2000/svg", "title");
    title.textContent = `${n.type}: ${n.label}${n.time ? `\n${n.time}` : ""}`;
    circle.appendChild(title);
    const text = document.createElementNS("http://www.w3.org/2000/svg", "text");
    text.setAttribute("x", n.x); text.setAttribute("y", n.y + r + 14);
    text.setAttribute("text-anchor", "middle");
    text.setAttribute("fill", "#e7ecf3");
    text.setAttribute("font-size", "11");
    text.setAttribute("opacity", "0.65");
    text.textContent = n.label.length > 12 ? n.label.slice(0, 12) + "…" : n.label;
    ng.appendChild(text);
    // 悬浮高亮：节点 + 关联边
    ng.addEventListener("mouseenter", () => {
      circle.setAttribute("opacity", "1");
      text.setAttribute("opacity", "1");
      text.setAttribute("font-weight", "bold");
      (edgeMap[n.id] || []).forEach(eg => {
        eg.querySelector("line").setAttribute("opacity", "0.9");
        const lbl = eg.querySelector("text");
        if (lbl) lbl.setAttribute("opacity", "1");
      });
    });
    ng.addEventListener("mouseleave", () => {
      circle.setAttribute("opacity", "0.85");
      text.setAttribute("opacity", "0.65");
      text.setAttribute("font-weight", "normal");
      (edgeMap[n.id] || []).forEach(eg => {
        eg.querySelector("line").setAttribute("opacity", "0.65");
        const lbl = eg.querySelector("text");
        if (lbl) lbl.setAttribute("opacity", "0.65");
      });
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
