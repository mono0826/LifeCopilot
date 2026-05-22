# LifeCopilot 分步实现路线图

按顺序完成；每步结束应能**独立运行或验证**。

---

## 第 1 步：项目骨架

- `pyproject.toml`、`.gitignore`、`.env.example`
- `src/lifecopilot/` 包结构（空模块即可）
- `core/config.py`：读取 `.env`
- **验证**：`python -c "from lifecopilot.core.config import get_settings"`

---

## 第 2 步：FastAPI 最小网关

- `api/app.py`、`main.py`
- `GET /api/v1/health`
- **验证**：`uvicorn lifecopilot.main:app` → 访问 health

---

## 第 3 步：LLM 接入

- `llm/factory.py`：mock / openai / qwen
- 友好错误提示（配额、403 等）
- **验证**：切换 `LIFECOPILOT_LLM_PROVIDER` 能创建模型

---

## 第 4 步：对话 API（无 Agent）

- `POST /api/v1/chat`：直连 LLM + 内存会话
- API Key 鉴权
- **验证**：curl 或 Swagger 能对话

---

## 第 5 步：聊天 Web 界面

- `/chat` 页面 + 静态资源
- 调用 `/api/v1/chat`
- **验证**：浏览器能聊

---

## 第 6 步：历史会话

- `GET /api/v1/session`、`GET /api/v1/session/{id}`（含 messages）
- 侧栏列表、刷新恢复
- **验证**：多轮后刷新仍能看到历史

---

## 第 7 步：ReAct Agent + 工具注册

- `agent/react_agent.py`、`tools_registry.py`
- chat 路由改为走 Agent
- **验证**：Agent 能调用至少 1 个工具

---

## 第 8 步：双轨记忆（Chroma + Neo4j）

- `memory/` 模块，fallback
- 记忆相关工具
- **验证**：写入 + 检索

---

## 第 9 步：CSP 规划引擎

- `planning/`：饮食、日程
- **验证**：规划工具返回可行方案

---

## 第 10 步：反茧房推荐

- `recommendation/`：偏好 + 探索 + reward
- **验证**：推荐工具可用

---

## 第 11 步：MCP 工具链

- 天气、日历、新闻、地图、营养（mock / 真实 API）
- **验证**：Agent 可调用 MCP 工具

---

## 第 12 步：Docker 编排

- `docker-compose.yml`：Neo4j、Chroma、app
- **验证**：`docker compose up` 一键启动

---

## 说明

- 详细目录见 [PROJECT_STRUCTURE.md](PROJECT_STRUCTURE.md)
- 某步可拆细（例如「只做会话 API」），直接告诉我即可
- 当前进度：**第 1–7 步已完成** → 下一步：第 8 步
