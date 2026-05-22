"""Web search tool for real-time / trending information."""

from __future__ import annotations

import json

from langchain_core.tools import BaseTool, StructuredTool

from lifecopilot.agent.tools.guard import guard_tool_function
from lifecopilot.integrations.web_search import get_web_search_service


def _run_web_search(query: str) -> str:
    svc = get_web_search_service()
    result = svc.search(query)
    return json.dumps(result, ensure_ascii=False)


def make_web_search_tool() -> BaseTool:
    return StructuredTool.from_function(
        func=guard_tool_function("web_search", _run_web_search),
        name="web_search",
        description=(
            "联网搜索最新信息（歌单、热榜、新闻、实时数据等）。"
            "当用户需要「最新/热门/网上推荐」或你不确定事实时使用；"
            "纯情感陪伴或经典推荐可不用本工具，直接用你的知识回答。"
        ),
    )
