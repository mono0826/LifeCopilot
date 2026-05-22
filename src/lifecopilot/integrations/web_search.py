"""Web search integration (DuckDuckGo with offline fallback)."""

from __future__ import annotations

import logging
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from lifecopilot.core.config import get_settings

logger = logging.getLogger(__name__)


@dataclass
class SearchHit:
    title: str
    snippet: str
    url: str

    def to_dict(self) -> dict[str, str]:
        return {"title": self.title, "snippet": self.snippet, "url": self.url}


class WebSearchService:
    def __init__(self, enabled: bool = True, max_results: int = 5) -> None:
        self._enabled = enabled
        self._max_results = max_results

    @property
    def backend(self) -> str:
        if not self._enabled:
            return "disabled"
        try:
            import duckduckgo_search  # noqa: F401

            return "duckduckgo"
        except ImportError:
            return "unavailable"

    def search(self, query: str, max_results: int | None = None) -> dict[str, Any]:
        q = (query or "").strip()
        if not q:
            return {
                "query": q,
                "backend": self.backend,
                "hits": [],
                "error": "empty_query",
            }

        if not self._enabled:
            return self._fallback_response(q, reason="disabled")

        cap = max_results or self._max_results
        try:
            hits = self._search_duckduckgo(q, cap)
            if hits:
                return {
                    "query": q,
                    "backend": "duckduckgo",
                    "hits": [h.to_dict() for h in hits],
                }
            return self._fallback_response(q, reason="no_results")
        except ImportError:
            logger.warning("duckduckgo-search not installed")
            return self._fallback_response(q, reason="package_missing")
        except Exception as e:
            logger.warning("Web search failed: %s", e)
            return self._fallback_response(q, reason=str(e))

    def _search_duckduckgo(self, query: str, max_results: int) -> list[SearchHit]:
        from duckduckgo_search import DDGS

        hits: list[SearchHit] = []
        with DDGS() as ddgs:
            for row in ddgs.text(query, max_results=max_results):
                hits.append(
                    SearchHit(
                        title=str(row.get("title") or ""),
                        snippet=str(row.get("body") or row.get("snippet") or ""),
                        url=str(row.get("href") or row.get("link") or ""),
                    )
                )
        return hits

    def _fallback_response(self, query: str, reason: str) -> dict[str, Any]:
        return {
            "query": query,
            "backend": "fallback",
            "hits": [
                {
                    "title": "联网搜索暂不可用",
                    "snippet": (
                        f"无法完成联网检索（{reason}）。"
                        "请基于你的知识回答，或提示用户安装 duckduckgo-search、检查网络。"
                    ),
                    "url": "",
                }
            ],
            "note": reason,
        }


@lru_cache
def get_web_search_service() -> WebSearchService:
    settings = get_settings()
    cfg = settings.yaml_config.get("web_search", {})
    enabled = bool(cfg.get("enabled", settings.web_search_enabled))
    max_results = int(cfg.get("max_results", settings.web_search_max_results))
    return WebSearchService(enabled=enabled, max_results=max_results)
