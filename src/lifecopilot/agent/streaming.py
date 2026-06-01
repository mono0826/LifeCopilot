"""Async streaming runners for LifeCopilotAgent."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from typing import Any

from langchain_classic.agents import AgentExecutor
from langchain_core.messages import AIMessageChunk, HumanMessage, SystemMessage

from lifecopilot.agent.routing import get_strategy_hint
from lifecopilot.agent.state import ConversationState
from lifecopilot.agent.stream_events import chunk_text
from lifecopilot.agent.tools.guard import AGENT_RETRY_USER_MESSAGE, is_agent_give_up_output
from lifecopilot.llm.errors import format_llm_error, is_recoverable_with_mock
logger = logging.getLogger(__name__)

_TOOL_LABELS = {
    "weather_tool": "天气",
    "web_search": "联网搜索",
    "memory_recall": "记忆检索",
    "plan_diet": "饮食规划",
    "recommend_items": "推荐",
}


def _tool_status(tool_name: str) -> str:
    label = _TOOL_LABELS.get(tool_name, tool_name)
    return f"正在调用 {label}…"


def _extract_output(step: Any) -> str | None:
    if isinstance(step, dict):
        if step.get("output"):
            return str(step["output"])
        if "return_values" in step:
            rv = step["return_values"]
            if isinstance(rv, dict) and rv.get("output"):
                return str(rv["output"])
    return None


async def stream_direct(
    agent: Any,
    message: str,
    history: str,
    strategy_hint: str,
) -> AsyncIterator[dict[str, Any]]:
    system = agent._load_system_prompt()
    if agent._uses_mock():
        system += "\n当前为 mock 模式，工具不可用，请基于内置知识简短回复（无法联网搜索）。"
    parts = [system, strategy_hint]
    if history:
        parts.append(f"对话历史:\n{history}")
    parts.append(f"用户: {message}")
    messages = [SystemMessage(content=parts[0]), HumanMessage(content="\n\n".join(parts[1:]))]

    yield {"type": "status", "content": "生成回复中…"}
    try:
        async for chunk in agent.llm.astream(messages):
            text = _chunk_content(chunk)
            if text:
                yield {"type": "token", "content": text}
    except Exception as e:
        err = format_llm_error(e)
        async for piece in chunk_text(err):
            yield {"type": "token", "content": piece}


async def stream_react(
    executor: AgentExecutor,
    inputs: dict[str, str],
    max_iterations: int,
) -> AsyncIterator[dict[str, Any]]:
    yield {"type": "status", "content": "思考中…"}
    final_output: str | None = None
    print(f"="*20)
    print(f"inputs = {inputs}\n")
    try:
        async for step in executor.astream(inputs):
            print(f"step = {step}\n")
            if isinstance(step, dict) and step.get("actions"):
                for action in step["actions"]:
                    tool = getattr(action, "tool", None)
                    if tool:
                        yield {"type": "status", "content": _tool_status(str(tool))}

            from lifecopilot.agent.tools.guard import AGENT_RETRY_USER_MESSAGE
            if not isinstance(step, dict):
                continue
            out = _extract_output(step)
            if out:
                final_output = out
    except Exception as e:
        logger.exception("ReAct stream failed: %s", e)
        if is_recoverable_with_mock(e):
            final_output = format_llm_error(e)
        else:
            final_output = AGENT_RETRY_USER_MESSAGE

    if not final_output:
        final_output = AGENT_RETRY_USER_MESSAGE
    elif is_agent_give_up_output(final_output):
        final_output = AGENT_RETRY_USER_MESSAGE

    yield {"type": "status", "content": "整理回答…"}
    async for piece in chunk_text(final_output, size=6, delay=0.01):
        yield {"type": "token", "content": piece}


def _chunk_content(chunk: Any) -> str:
    content = getattr(chunk, "content", None)
    if isinstance(content, str):
        return content
    if isinstance(chunk, AIMessageChunk):
        return str(chunk.content or "")
    return ""
