"""Recommendation tool (stub until step 10)."""

from __future__ import annotations

import json

from langchain_core.tools import BaseTool, tool


def make_recommend_items_tool() -> BaseTool:
    @tool
    def recommend_items(topic: str = "生活", count: int = 3) -> str:
        """推荐内容或活动（第 10 步接入反茧房推荐）。"""
        items = [f"{topic} 推荐 {i + 1}" for i in range(max(1, min(count, 5)))]
        return json.dumps({"topic": topic, "items": items, "note": "推荐模块占位"}, ensure_ascii=False)

    return recommend_items
