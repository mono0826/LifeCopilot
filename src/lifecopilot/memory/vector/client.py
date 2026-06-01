"""Chroma client wrapper with health check."""

from __future__ import annotations

import logging
from typing import Any

import chromadb
from chromadb.api import ClientAPI

from lifecopilot.core.config import Settings

logger = logging.getLogger(__name__)

_COLLECTION_NAME = "lifecopilot_memory"


class ChromaClient:
    """Chroma 向量库客户端（持久化到磁盘）。"""

    def __init__(self, settings: Settings, user_id: str = "default"):
        self.user_id = user_id
        try:
            persist_dir = settings.chroma_persist_dir
            self._client: ClientAPI = chromadb.PersistentClient(path=persist_dir)
            self._collection = self._client.get_or_create_collection(
                name=_COLLECTION_NAME,
                metadata={"hnsw:space": "cosine"},
            )
            self._healthy = True
            logger.info("Chroma ready at %s (collection=%s)", persist_dir, _COLLECTION_NAME)

            # 轻量健康探测：验证 Rust 扩展可用
            try:
                self._collection.count()
            except Exception as probe_err:
                logger.warning("Chroma health probe failed, marking unhealthy: %s", probe_err)
                self._healthy = False
                self._collection = None
        except Exception as e:
            logger.error("Chroma client init error: %s", e)
            self._healthy = False
            self._client = None
            self._collection = None

    @property
    def healthy(self) -> bool:
        return self._healthy and self._collection is not None

    # ---- CRUD ----

    def upsert(
        self,
        text: str,
        tags: list[str] | None = None,
        source: str = "chat",
        metadata: dict[str, Any] | None = None,
    ) -> str | None:
        """写入一条记录，返回 doc_id。"""
        if not self.healthy:
            return None

        from lifecopilot.llm.factory import create_embeddings

        embeddings = create_embeddings()
        embedding = embeddings.embed_query(text)

        doc_id = f"{self.user_id}:{hash(text)}"
        meta = {
            "user_id": self.user_id,
            "source": source,
            "tags": ",".join(tags or []),
            "text_preview": text[:200],
        }
        if metadata:
            meta.update(metadata)

        # 先尝试删除已有记录（避免重复）
        try:
            self._collection.delete(ids=[doc_id])
        except Exception:
            pass

        self._collection.add(
            ids=[doc_id],
            embeddings=[embedding],
            documents=[text],
            metadatas=[meta],
        )
        return doc_id

    def search(self, query: str, top_k: int = 5) -> list[dict[str, Any]]:
        """按语义搜索最相似的记忆。"""
        if not self.healthy:
            return []

        from lifecopilot.llm.factory import create_embeddings

        embeddings = create_embeddings()
        query_embedding = embeddings.embed_query(query)

        results = self._collection.query(
            query_embeddings=[query_embedding],
            n_results=min(top_k, 20),
            where={"user_id": self.user_id},
        )

        hits: list[dict[str, Any]] = []
        ids = results.get("ids", [[]])[0]
        docs = results.get("documents", [[]])[0]
        dists = results.get("distances", [[]])[0]
        metas = results.get("metadatas", [[]])[0]

        for i in range(len(ids)):
            score = 1.0 - (dists[i] if i < len(dists) else 0.0)
            hits.append({
                "id": ids[i],
                "text": docs[i] if i < len(docs) else "",
                "metadata": metas[i] if i < len(metas) else {},
                "score": round(score, 4),
            })

        hits.sort(key=lambda x: x["score"], reverse=True)
        return hits

    def delete(self, doc_id: str) -> bool:
        if not self.healthy:
            return False
        try:
            self._collection.delete(ids=[doc_id])
            return True
        except Exception as e:
            logger.warning("Chroma delete failed: %s", e)
            return False
