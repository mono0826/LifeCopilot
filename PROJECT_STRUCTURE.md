# LifeCopilot 项目目录结构

基于架构图：用户输入 → FastAPI 对话网关 → ReAct Agent → 功能模块 → 存储/基础设施。

```
LifeCopilot/
├── README.md
├── pyproject.toml                    # 依赖与构建（Poetry / uv / hatch 任选）
├── .env.example
├── .gitignore
│
├── docker/                           # 容器化部署
│   ├── docker-compose.yml            # Neo4j、Chroma、应用服务编排
│   ├── Dockerfile
│   └── init/                         # 数据库初始化脚本
│       ├── neo4j/
│       └── chroma/
│
├── config/                           # 配置（非密钥）
│   ├── settings.yaml                 # 默认配置
│   ├── logging.yaml
│   └── prompts/                      # Agent / 模块提示词模板
│       ├── react_agent.yaml
│       └── modules/
│
├── src/
│   └── lifecopilot/                  # 主包
│       ├── __init__.py
│       ├── main.py                   # 应用入口（uvicorn 启动）
│       │
│       ├── api/                      # 【紫色】FastAPI 对话网关
│       │   ├── __init__.py
│       │   ├── app.py                # FastAPI 实例、中间件、路由挂载
│       │   ├── deps.py               # 依赖注入（鉴权、会话、Agent 工厂）
│       │   ├── middleware/
│       │   │   ├── auth.py           # 鉴权
│       │   │   ├── retry.py          # 异常重试
│       │   │   └── logging.py
│       │   ├── routers/
│       │   │   ├── chat.py           # 对话接口（多轮上下文）
│       │   │   ├── health.py
│       │   │   └── session.py        # 会话管理
│       │   └── schemas/
│       │       ├── chat.py           # 请求/响应 DTO
│       │       └── session.py
│       │
│       ├── agent/                    # 【紫色】ReAct Agent（LangChain）
│       │   ├── __init__.py
│       │   ├── react_agent.py        # ReAct 编排：推理→工具→观察→回答
│       │   ├── callbacks/            # 流式输出、日志、指标
│       │   ├── tools_registry.py     # 聚合各模块暴露给 Agent 的工具
│       │   └── state.py              # Agent 运行态 / 对话状态
│       │
│       ├── llm/                      # 【紫色】LLM 接入层
│       │   ├── __init__.py
│       │   ├── factory.py            # GPT-4o / Qwen 等模型工厂
│       │   ├── providers/
│       │   │   ├── openai.py
│       │   │   └── qwen.py
│       │   └── embeddings.py         # 向量化（供 Chroma 使用）
│       │
│       ├── memory/                   # 【绿色】双轨记忆系统
│       │   ├── __init__.py
│       │   ├── service.py            # 统一记忆门面（图谱 + 向量联合检索）
│       │   ├── graph/                # Neo4j 知识图谱
│       │   │   ├── client.py
│       │   │   ├── schema.py         # 节点/关系类型定义
│       │   │   ├── repository.py     # Cypher 读写
│       │   │   └── ingest.py         # 知识写入管道
│       │   └── vector/               # Chroma 向量库
│       │       ├── client.py
│       │       ├── collections.py    # 集合划分（偏好、事实、对话片段等）
│       │       └── retriever.py      # 相似度检索
│       │
│       ├── planning/                 # 【棕色】CSP 规划引擎
│       │   ├── __init__.py
│       │   ├── engine.py             # CSP 求解入口
│       │   ├── constraints/          # 约束建模
│       │   │   ├── base.py
│       │   │   └── registry.py
│       │   ├── domains/              # 领域模型
│       │   │   ├── diet.py           # 饮食
│       │   │   └── schedule.py       # 日程
│       │   └── solvers/              # 求解器适配（OR-Tools / python-constraint 等）
│       │       └── ortools_adapter.py
│       │
│       ├── recommendation/           # 【黄色】反茧房推荐
│       │   ├── __init__.py
│       │   ├── service.py            # 推荐编排
│       │   ├── channels/
│       │   │   ├── preference.py     # 偏好通道
│       │   │   └── exploration.py    # 探索通道
│       │   ├── reward_model.py       # 奖励模型打分
│       │   └── fusion.py             # 双通道融合策略
│       │
│       ├── mcp/                      # 【蓝色】MCP 工具链
│       │   ├── __init__.py
│       │   ├── server.py             # MCP Server 宿主（可选独立进程）
│       │   ├── client.py             # 调用外部 MCP 服务
│       │   └── tools/                # 各工具实现（供 Agent tools_registry 注册）
│       │       ├── weather.py
│       │       ├── calendar.py
│       │       ├── news.py
│       │       ├── maps.py
│       │       └── nutrition.py
│       │
│       ├── core/                     # 跨模块公共能力
│       │   ├── config.py             # 配置加载（pydantic-settings）
│       │   ├── exceptions.py
│       │   ├── events.py             # 领域事件（可选）
│       │   └── utils/
│       │
│       └── integrations/             # 第三方 SDK 薄封装（与业务解耦）
│           ├── neo4j_driver.py
│           └── chroma_client.py
│
├── tests/
│   ├── conftest.py
│   ├── api/
│   ├── agent/
│   ├── memory/
│   ├── planning/
│   ├── recommendation/
│   └── mcp/
│
├── scripts/                          # 运维与开发脚本
│   ├── seed_neo4j.py
│   ├── seed_chroma.py
│   └── run_dev.sh
│
└── docs/
    ├── architecture.md               # 与架构图对应的说明
    └── api.md
```

## 模块与架构图对应关系

| 架构图组件 | 目录 |
|-----------|------|
| FastAPI 对话网关 | `src/lifecopilot/api/` |
| ReAct Agent (LangChain) | `src/lifecopilot/agent/` |
| GPT-4o / Qwen | `src/lifecopilot/llm/` |
| 双轨记忆（Neo4j + Chroma） | `src/lifecopilot/memory/` |
| CSP 规划引擎 | `src/lifecopilot/planning/` |
| 反茧房推荐 | `src/lifecopilot/recommendation/` |
| MCP 工具链 | `src/lifecopilot/mcp/` |
| Docker / 数据库 | `docker/` + `integrations/` |

## 数据流（简要）

```
用户 → api/routers/chat → agent/react_agent
                              ├→ memory/service（检索/写入）
                              ├→ planning/engine（约束求解）
                              ├→ recommendation/service
                              └→ mcp/tools/* + tools_registry
```

## 设计原则

1. **网关与 Agent 分离**：`api` 只负责 HTTP、鉴权、会话；业务推理在 `agent`。
2. **工具统一注册**：各模块在 `agent/tools_registry.py` 注册 LangChain Tool，ReAct 无感调用。
3. **记忆双轨不混写**：`memory/graph` 与 `memory/vector` 独立实现，由 `memory/service.py` 对外统一 API。
4. **MCP 可独立部署**：`mcp/server.py` 可单独容器运行，应用侧通过 `mcp/client.py` 连接。
5. **配置外置**：密钥走 `.env`，业务参数走 `config/settings.yaml`。

## 建议的首期实现顺序

1. `core` + `llm` + `api`（最小对话闭环）
2. `agent` + `mcp/tools`（占位工具）
3. `memory/vector`（Chroma）→ `memory/graph`（Neo4j）
4. `planning` → `recommendation`
5. `docker/docker-compose.yml` 一键拉起依赖
