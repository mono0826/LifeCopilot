"""LLM factory: mock / OpenAI / DeepSeek."""

from __future__ import annotations

import asyncio
import logging
from typing import Any

from langchain_core.embeddings import Embeddings
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, AIMessageChunk, BaseMessage
from langchain_core.outputs import ChatGeneration, ChatGenerationChunk, ChatResult

from lifecopilot.core.config import Settings, get_settings

logger = logging.getLogger(__name__)


class MockChatModel(BaseChatModel):
    """无 API Key 时的离线模型，用于本地联调。"""

    @property
    def _llm_type(self) -> str:
        return "mock-chat"

    def _generate(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ) -> ChatResult:
        last = messages[-1].content if messages else ""
        text = (
            "[Mock LLM] 当前为 mock 模式。"
            "配置 OPENAI_API_KEY 或 QWEN_API_KEY 并设置对应 provider 后可使用真实模型。\n"
            f"输入摘要: {str(last)[:200]}"
        )
        return ChatResult(generations=[ChatGeneration(message=AIMessage(content=text))])

    @property
    def _identifying_params(self) -> dict[str, Any]:
        return {"model": "mock"}

    async def _astream(
        self,
        messages: list[BaseMessage],
        stop: list[str] | None = None,
        run_manager: Any = None,
        **kwargs: Any,
    ):
        result = self._generate(messages, stop=stop, run_manager=run_manager, **kwargs)
        text = result.generations[0].message.content or ""
        step = 10
        for i in range(0, len(text), step):
            yield ChatGenerationChunk(
                message=AIMessageChunk(content=text[i : i + step]),
                generation_info=result.generations[0].generation_info,
            )
            await asyncio.sleep(0.02)


class MockEmbeddings(Embeddings):
    """无 embedding API 时的占位实现（第 8 步记忆模块使用）。"""

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._vec(t) for t in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._vec(text)

    @staticmethod
    def _vec(text: str, dim: int = 64) -> list[float]:
        import hashlib

        h = hashlib.sha256(text.encode()).digest()
        return [((h[i % len(h)] / 255.0) * 2 - 1) for i in range(dim)]


def create_chat_model(settings: Settings | None = None) -> BaseChatModel:
    settings = settings or get_settings()
    provider = settings.llm_provider.lower().strip()

    if provider == "openai" and settings.openai_api_key:
        return _create_openai(settings)

    if provider == "deepseek" and settings.deepseek_api_key:
        return _create_deepseek(settings)

    if settings.openai_api_key and provider not in ("mock", "deepseek"):
        logger.info("Falling back to OpenAI with key present")
        return _create_openai(settings)

    logger.warning("No usable LLM API key; using MockChatModel (provider=%s)", provider)
    return MockChatModel()


def create_embeddings(settings: Settings | None = None) -> Embeddings:
    settings = settings or get_settings()
    if settings.embedding_provider.lower() == "openai" and settings.openai_api_key:
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings(api_key=settings.openai_api_key)
    if settings.openai_api_key:
        from langchain_openai import OpenAIEmbeddings

        return OpenAIEmbeddings(api_key=settings.openai_api_key)
    logger.warning("No embedding API key; using MockEmbeddings")
    return MockEmbeddings()


def describe_chat_model(model: BaseChatModel) -> dict[str, str]:
    """返回模型类型描述，供调试接口使用。"""
    if isinstance(model, MockChatModel):
        return {"type": "mock", "model": "mock-chat"}
    params = getattr(model, "_identifying_params", None) or {}
    if callable(params):
        params = params()
    name = params.get("model_name") or params.get("model") or model.__class__.__name__
    return {"type": model.__class__.__name__, "model": str(name)}


def _create_openai(settings: Settings) -> BaseChatModel:
    from langchain_openai import ChatOpenAI

    kwargs: dict[str, Any] = {
        "model": settings.openai_model,
        "api_key": settings.openai_api_key,
        "temperature": 0.3,
        "streaming": True,
    }
    if settings.openai_base_url:
        kwargs["base_url"] = settings.openai_base_url
    logger.info("Using OpenAI model: %s", settings.openai_model)
    return ChatOpenAI(**kwargs)


def _create_deepseek(settings: Settings) -> BaseChatModel:
    from langchain_openai import ChatOpenAI

    logger.info("Using DeepSeek model: %s", settings.deepseek_model)
    return ChatOpenAI(
        model=settings.deepseek_model,
        api_key=settings.deepseek_api_key,
        base_url=settings.deepseek_base_url,
        temperature=0.3,
        streaming=True,
    )
