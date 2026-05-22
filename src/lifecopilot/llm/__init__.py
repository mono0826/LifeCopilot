"""LLM layer."""

from lifecopilot.llm.errors import format_llm_error, is_recoverable_with_mock
from lifecopilot.llm.factory import (
    MockChatModel,
    create_chat_model,
    create_embeddings,
    describe_chat_model,
)

__all__ = [
    "MockChatModel",
    "create_chat_model",
    "create_embeddings",
    "describe_chat_model",
    "format_llm_error",
    "is_recoverable_with_mock",
]
