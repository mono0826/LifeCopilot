"""Chat orchestration via ReAct Agent with session window management."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from typing import Any

from lifecopilot.agent.react_agent import get_agent
from lifecopilot.agent.state import ConversationState
from lifecopilot.agent.stream_events import format_sse

logger = logging.getLogger(__name__)


def _maybe_compress(state: ConversationState) -> None:
    """自动触发会话压缩（内容超窗口 50% 时）。"""
    if state.needs_compress():
        logger.info(
            "Session %s content_size=%d exceeds 50%% window, compressing",
            state.session_id,
            state.content_size(),
        )
        state.try_auto_compress()


def run_chat(message: str, state: ConversationState) -> str:
    _maybe_compress(state)
    agent = get_agent(state.user_id)
    return agent.run(message, state)


async def stream_chat_events(
    message: str, state: ConversationState
) -> AsyncIterator[str]:
    """SSE 文本块（`data: {...}\\n\\n`）。"""
    _maybe_compress(state)
    print(f"压缩")

    agent = get_agent(state.user_id)
    async for event in agent.astream_run(message, state):
        yield format_sse(event)
