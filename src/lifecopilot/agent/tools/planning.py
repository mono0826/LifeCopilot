"""Diet planning tool (stub until step 9)."""

from __future__ import annotations

import json

from langchain_core.tools import BaseTool, tool


def make_plan_diet_tool() -> BaseTool:
    @tool
    def plan_diet(goal: str = "均衡饮食", days: int = 1) -> str:
        """根据目标生成饮食规划草案（第 9 步接入 CSP 引擎）。"""
        return json.dumps(
            {
                "goal": goal,
                "days": days,
                "plan": ["早餐: 燕麦+水果", "午餐: 鸡胸+蔬菜", "晚餐: 鱼+杂粮"],
                "note": "规划引擎占位",
            },
            ensure_ascii=False,
        )

    return plan_diet
