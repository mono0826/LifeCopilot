"""Chat orchestration via ReAct Agent (step 7)."""

from __future__ import annotations

from collections.abc import AsyncIterator
from typing import Any

from lifecopilot.agent.react_agent import get_agent
from lifecopilot.agent.state import ConversationState
from lifecopilot.agent.stream_events import format_sse


def run_chat(message: str, state: ConversationState) -> str:
    agent = get_agent(state.user_id)
    return agent.run(message, state)


async def stream_chat_events(
    message: str, state: ConversationState
) -> AsyncIterator[str]:
    """SSE 文本块（`data: {...}\\n\\n`）。"""
    agent = get_agent(state.user_id)
    async for event in agent.astream_run(message, state):
        yield format_sse(event)
