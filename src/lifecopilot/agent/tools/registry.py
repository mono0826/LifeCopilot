"""Aggregate LangChain tools for the ReAct agent."""

from __future__ import annotations

from langchain_core.tools import BaseTool

from lifecopilot.agent.tools.memory import make_memory_recall_tool
from lifecopilot.agent.tools.planning import make_plan_diet_tool
from lifecopilot.agent.tools.recommendation import make_recommend_items_tool
from lifecopilot.agent.tools.weather import make_weather_tool
from lifecopilot.agent.tools.web_search import make_web_search_tool


def build_tools(user_id: str = "default") -> list[BaseTool]:
    return [
        make_weather_tool(),
        make_web_search_tool(),
        make_memory_recall_tool(user_id),
        make_plan_diet_tool(),
        make_recommend_items_tool(),
    ]
