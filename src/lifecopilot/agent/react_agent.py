"""LangChain ReAct Agent with tool error fallback."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from langchain_classic.agents import AgentExecutor, create_react_agent
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.prompts import PromptTemplate

from lifecopilot.agent.routing import get_strategy_hint
from lifecopilot.agent.state import ConversationState
from lifecopilot.agent.streaming import stream_direct, stream_react
from lifecopilot.agent.tools_registry import build_tools
from lifecopilot.agent.tools.guard import (
    AGENT_RETRY_USER_MESSAGE,
    create_parsing_error_handler,
    is_agent_give_up_output,
)
from lifecopilot.core.config import CONFIG_DIR, get_settings
from lifecopilot.llm.errors import format_llm_error, is_recoverable_with_mock
from lifecopilot.llm.factory import MockChatModel, create_chat_model

logger = logging.getLogger(__name__)

REACT_TEMPLATE = """{system}

你有以下工具:
{tools}

工具名称: {tool_names}

使用以下格式:

Question: 需要回答的输入问题
Thought: 你应该思考要做什么
Action: 要采取的行动，必须是 [{tool_names}] 之一
Action Input: 行动的输入
Observation: 行动的结果（可能是 JSON，含 kind/error_type/hint，出错时请按 hint 修正后重试）
... (Thought/Action/Action Input/Observation 可重复，最多 {max_iterations} 次)
Thought: 我现在知道最终答案了
Final Answer: 对原始问题的最终回答

开始!

{strategy_hint}

对话历史:
{chat_history}

Question: {input}
Thought:{agent_scratchpad}"""


class LifeCopilotAgent:
    def __init__(self, user_id: str = "default"):
        self.user_id = user_id
        self.settings = get_settings()
        self.llm = create_chat_model(self.settings)
        self.tools = build_tools(user_id)
        self._tool_names = [t.name for t in self.tools]
        self._max_iterations = self.settings.agent_max_iterations
        system = self._load_system_prompt()
        self.prompt = PromptTemplate(
            template=REACT_TEMPLATE,
            input_variables=["input", "agent_scratchpad", "chat_history", "strategy_hint"],
            partial_variables={
                "tools": "\n".join(f"{t.name}: {t.description}" for t in self.tools),
                "tool_names": ", ".join(self._tool_names),
                "system": system,
                "max_iterations": str(self._max_iterations),
            },
        )
        self._executor: AgentExecutor | None = None

    def _load_system_prompt(self) -> str:
        path = CONFIG_DIR / "prompts" / "react_agent.yaml"
        if path.exists():
            with path.open(encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            return data.get("system", "你是 LifeCopilot 生活助手。")
        return "你是 LifeCopilot 生活助手。"

    @property
    def executor(self) -> AgentExecutor:
        if self._executor is None:
            agent = create_react_agent(self.llm, self.tools, self.prompt)
            cfg = self.settings.yaml_config.get("agent", {})
            parse_handler = create_parsing_error_handler(self._tool_names)
            self._executor = AgentExecutor(
                agent=agent,
                tools=self.tools,
                verbose=bool(cfg.get("verbose", False)),
                max_iterations=self._max_iterations,
                max_execution_time=self.settings.agent_max_execution_time,
                early_stopping_method=self.settings.agent_early_stopping_method,
                handle_parsing_errors=parse_handler,
            )
        return self._executor

    def _uses_mock(self) -> bool:
        return isinstance(self.llm, MockChatModel) or self.settings.llm_provider.lower() == "mock"

    def run(self, message: str, state: ConversationState) -> str:
        history = state.history_text()
        strategy_hint = get_strategy_hint(message)
        if self._uses_mock():
            output = self._run_direct(message, history, strategy_hint)
        else:
            output = self._run_react(message, history, strategy_hint)
        state.add_user_message(message)
        state.add_ai_message(output)
        return output

    async def astream_run(
        self, message: str, state: ConversationState
    ) -> AsyncIterator[dict[str, Any]]:
        """流式事件：status / token / done。"""
        history = state.history_text()
        strategy_hint = get_strategy_hint(message)
        tokens: list[str] = []

        yield {"type": "session", "session_id": state.session_id}

        if self._uses_mock():
            stream = stream_direct(self, message, history, strategy_hint)
        else:
            inputs = {
                "input": message,
                "chat_history": history or "（无历史）",
                "strategy_hint": strategy_hint,
            }
            stream = stream_react(self.executor, inputs, self._max_iterations)

        try:
            async for event in stream:
                if event.get("type") == "token":
                    tokens.append(str(event.get("content", "")))
                yield event
            output = "".join(tokens)
        except Exception as e:
            logger.exception("astream_run failed: %s", e)
            output = format_llm_error(e) if is_recoverable_with_mock(e) else AGENT_RETRY_USER_MESSAGE
            yield {"type": "token", "content": output}

        state.add_user_message(message)
        state.add_ai_message(output)
        yield {
            "type": "done",
            "session_id": state.session_id,
            "reply": output,
            "metadata": {
                "message_count": len(state.messages),
                "mode": "react_agent",
                "stream": True,
            },
        }

    def _run_react(self, message: str, history: str, strategy_hint: str) -> str:
        try:
            result = self.executor.invoke(
                {
                    "input": message,
                    "chat_history": history or "（无历史）",
                    "strategy_hint": strategy_hint,
                }
            )
            output = result.get("output", str(result))
            if is_agent_give_up_output(output):
                logger.warning("ReAct exhausted %s iterations without final answer", self._max_iterations)
                return AGENT_RETRY_USER_MESSAGE
            return output
        except Exception as e:
            logger.exception("ReAct failed: %s", e)
            if is_recoverable_with_mock(e):
                return format_llm_error(e)
            return AGENT_RETRY_USER_MESSAGE

    def _run_direct(self, message: str, history: str, strategy_hint: str) -> str:
        system = self._load_system_prompt()
        if self._uses_mock():
            system += "\n当前为 mock 模式，工具不可用，请基于内置知识简短回复（无法联网搜索）。"
        parts = [system, strategy_hint]
        if history:
            parts.append(f"对话历史:\n{history}")
        parts.append(f"用户: {message}")
        try:
            resp = self.llm.invoke(
                [SystemMessage(content=parts[0]), HumanMessage(content="\n\n".join(parts[1:]))]
            )
            return resp.content if hasattr(resp, "content") else str(resp)
        except Exception as e:
            return format_llm_error(e)


@lru_cache
def get_agent(user_id: str = "default") -> LifeCopilotAgent:
    return LifeCopilotAgent(user_id=user_id)
