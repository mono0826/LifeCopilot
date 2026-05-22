"""Weather tool (stub for step 7; real API in step 11)."""

from __future__ import annotations

from langchain_core.tools import BaseTool, StructuredTool

from lifecopilot.agent.tools.guard import guard_tool_function


def _fetch_weather(city: str) -> str:
    return f"【天气占位】{city}：晴，18-25℃，微风（stub）"


def make_weather_tool() -> BaseTool:
    return StructuredTool.from_function(
        func=guard_tool_function("weather_tool", _fetch_weather),
        name="weather_tool",
        description="查询指定城市的当前天气概况。",
    )
