"""High-level retriever for vector memory (convenience wrapper)."""

from __future__ import annotations

from typing import Any

from lifecopilot.memory.vector.client import ChromaClient


class VectorRetriever:
    """提供与 LangChain retriever 类似的接口。"""

    def __init__(self, client: ChromaClient):
        self._client = client

    def get_relevant_documents(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        return self._client.search(query, top_k=top_k)
