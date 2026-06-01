# LifeCopilot

项目已清空，准备**从零分步实现**。

## 保留文件

| 文件 | 说明 |
|------|------|
| [PROJECT_STRUCTURE.md](PROJECT_STRUCTURE.md) | 目标架构与目录设计（蓝图） |
| [BUILD_STEPS.md](BUILD_STEPS.md) | 分步实现路线图 |
| `.env` | 你的本地配置（可按步更新） |

`.venv` 为旧环境，第 1 步会重建依赖时可删除后重装。

## 第 2 步：启动 API

```powershell
cd f:\AllProjects\Agent\LifeCopilot
pip install -e ".[dev]"
uvicorn lifecopilot.main:app --reload --host 127.0.0.1 --port 8000
```

- 健康检查：http://127.0.0.1:8000/api/v1/health
- API 文档：http://127.0.0.1:8000/docs

```powershell
pytest tests/ -q
```

## 第 3 步：LLM 状态

```powershell
# .env 中 LIFECOPILOT_LLM_PROVIDER=mock | openai | deepseek
curl http://127.0.0.1:8000/api/v1/llm/status
# 开发环境可探测真实调用：POST /api/v1/llm/probe?message=你好
```

## 第 4 步：对话 API

```powershell
curl -X POST http://127.0.0.1:8000/api/v1/chat ^
  -H "Content-Type: application/json" ^
  -H "X-API-Key: dev-secret-key-change-me" ^
  -d "{\"message\": \"你好\"}"
```

同一 `session_id` 可继续多轮对话。Swagger：`POST /api/v1/chat`。

## 第 5 步：聊天界面

启动服务后浏览器打开：**http://127.0.0.1:8000/chat**

开发环境会自动填充 API Key；也可在右上角「设置」中手动填写。

## 第 6 步：历史会话

- 左侧栏列出历史对话，点击可加载完整消息
- 刷新页面后根据 `session_id` 自动恢复
- API：`GET /api/v1/session`、`GET /api/v1/session/{id}`、`DELETE ...`

## 第 7 步：ReAct Agent

对话已改为走 **ReAct Agent**，可用工具（当前为占位）：

- `weather_tool`、`memory_recall`、`plan_diet`、`recommend_items`

`mock` 模式仍直连 LLM；`openai` / `qwen` 会启用 ReAct。可问：「北京天气怎么样？」

```powershell
pip install -e ".[dev]"
pytest tests/agent/test_agent.py -q
```

## 如何继续

对我说：**「开始第 8 步」**（见 `BUILD_STEPS.md`）。

每一步都会：写少量代码 → 说明如何运行验证 → 通过后再进入下一步。
