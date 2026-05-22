"""Chat orchestration via ReAct Agent (step 7)."""

from __future__ import annotations

from lifecopilot.agent.react_agent import get_agent
from lifecopilot.agent.state import ConversationState


def run_chat(message: str, state: ConversationState) -> str:
    agent = get_agent(state.user_id)
    return agent.run(message, state)
