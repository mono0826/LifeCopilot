"""Conversation state for multi-turn chat with auto-compression."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from langchain_core.messages import AIMessage, BaseMessage, HumanMessage, SystemMessage

from lifecopilot.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class ConversationState:
    session_id: str
    user_id: str = "default"
    messages: list[BaseMessage] = field(default_factory=list)
    metadata: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)

    # ---- 窗口管理 ----

    def content_size(self) -> int:
        """返回所有消息的总字符数（用于窗口计算）。"""
        return sum(len(str(m.content)) for m in self.messages)

    def needs_compress(self) -> bool:
        """内容是否已达窗口 50%？"""
        settings = get_settings()
        threshold = int(settings.session_window_size * settings.session_compress_ratio)
        return self.content_size() > threshold

    def compress(self, summary: str | None = None) -> bool:
        """压缩历史消息。返回 True 表示执行了压缩。

        策略：将前 2/3 消息合并为一条 SystemMessage（摘要），
        保留最新 1/3 消息完整。summary 为空时做简单截断。
        """
        if not self.messages:
            return False

        n = len(self.messages)
        # 保留后 1/3（至少 2 条）
        keep = max(n // 3, 2)
        if keep >= n:
            return False

        old = self.messages[: n - keep]
        recent = self.messages[n - keep :]

        if summary:
            # 用 LLM 生成的摘要
            compressed = SystemMessage(content=f"[历史摘要]\n{summary}")
        else:
            # 简单截断：合并前几条消息的文本
            lines = []
            for m in old:
                role = "用户" if isinstance(m, HumanMessage) else "助手"
                text = str(m.content)[:500]
                lines.append(f"{role}: {text}")
            text = "\n".join(lines)
            prefix = f"[压缩历史 - 共{len(old)}条消息，以下为摘要]\n"
            compressed = SystemMessage(content=prefix + text[:3000])

        self.messages = [compressed] + recent
        self._touch()
        logger.info(
            "Session %s compressed: %d -> %d messages (size: %d chars)",
            self.session_id,
            n,
            len(self.messages),
            self.content_size(),
        )
        return True

    def try_auto_compress(self) -> bool:
        """按配置自动压缩（由 chat_service 驱动）。"""
        if not self.needs_compress():
            return False
        return self.compress(summary=None)

    # ---- 原有方法 ----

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
            elif isinstance(m, SystemMessage):
                items.append({"role": "system", "content": str(m.content)})
        return items
