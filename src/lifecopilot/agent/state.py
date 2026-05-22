"""Conversation state for multi-turn chat (in-memory)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage


@dataclass
class ConversationState:
    session_id: str
    user_id: str = "default"
    messages: list[BaseMessage] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    def add_user_message(self, content: str) -> None:
        self.messages.append(HumanMessage(content=content))
        self._touch()

    def add_ai_message(self, content: str) -> None:
        self.messages.append(AIMessage(content=content))
        self._touch()

    def _touch(self) -> None:
        self.updated_at = datetime.utcnow()

    def history_text(self, max_turns: int = 10) -> str:
        recent = self.messages[-max_turns * 2 :]
        lines = []
        for m in recent:
            role = "用户" if isinstance(m, HumanMessage) else "助手"
            lines.append(f"{role}: {m.content}")
        return "\n".join(lines)

    def to_lc_messages(self, system_prompt: str) -> list[BaseMessage]:
        """转为 LangChain 消息列表，供 LLM 调用。"""
        out: list[BaseMessage] = [SystemMessage(content=system_prompt)]
        out.extend(self.messages)
        return out

    def preview_text(self, max_len: int = 32) -> str:
        for m in self.messages:
            if isinstance(m, HumanMessage):
                text = str(m.content).strip().replace("\n", " ")
                return (text[:max_len] + "…") if len(text) > max_len else (text or "新对话")
        return "新对话"

    def to_message_dicts(self) -> list[dict[str, str]]:
        items: list[dict[str, str]] = []
        for m in self.messages:
            if isinstance(m, HumanMessage):
                items.append({"role": "user", "content": str(m.content)})
            elif isinstance(m, AIMessage):
                items.append({"role": "assistant", "content": str(m.content)})
        return items
