"""Memory recall tool (stub until step 8)."""

from __future__ import annotations

import json

from langchain_core.tools import BaseTool, tool


def make_memory_recall_tool(user_id: str = "default") -> BaseTool:
    @tool
    def memory_recall(query: str) -> str:
        """检索用户偏好与历史事实（第 8 步将接入 Neo4j + Chroma）。"""
        return json.dumps(
            {
                "user_id": user_id,
                "query": query,
                "hits": [],
                "note": "记忆模块占位，第 8 步实现",
            },
            ensure_ascii=False,
        )

    return memory_recall
