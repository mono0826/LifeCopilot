"""Per-turn hints: when to use built-in knowledge vs web search."""

from __future__ import annotations

import re

# 倾向联网：时效、榜单、显式要搜
_WEB_SEARCH_PATTERNS = re.compile(
    r"最新|热门|热搜|排行|榜单|实时|今年|20\d{2}年?|网上|联网|搜索一下|搜一下|"
    r"帮我查|查一下|新闻|刚出|现在流行|平台|歌单推荐|豆瓣|网易云|QQ音乐|"
    r"latest|trending|search",
    re.I,
)

# 倾向内置：情感、陪伴、通用建议（仍可叠加搜索）
_DIRECT_PATTERNS = re.compile(
    r"伤心|难过|郁闷|焦虑|孤独|安慰|治愈|听什么歌|推荐歌|放什么歌|"
    r"怎么办|为什么|是什么|好不好|适合我",
    re.I,
)

# 倾向查记忆：用户个人信息、历史对话
_MEMORY_PATTERNS = re.compile(
    r"我是谁|我叫什么|还记得我|我之前|我说过|我的名字|知道我吗|"
    r"你还记不记得|你记得|我告诉过你",
    re.I,
)


def get_strategy_hint(message: str) -> str:
    """生成注入 ReAct 的策略提示，引导「内置知识 / 联网搜索 / 记忆查询」多路径。"""
    text = (message or "").strip()
    wants_web = bool(_WEB_SEARCH_PATTERNS.search(text))
    can_direct = bool(_DIRECT_PATTERNS.search(text))
    needs_memory = bool(_MEMORY_PATTERNS.search(text))

    if needs_memory:
        return (
            "【回答策略】用户询问关于他自己的信息，请用 memory_recall 工具查询你的记忆，"
            "然后根据查询结果回答。"
        )

    if wants_web and can_direct:
        return (
            "【回答策略】用户问题兼具情感/推荐与时效信息。"
            "可先基于你的知识共情并给出经典建议，再调用 web_search 补充最新歌单或热榜，"
            "最后在 Final Answer 中综合两条路径的结果。"
        )
    if wants_web:
        return (
            "【回答策略】用户需要较新或可查的信息，优先调用 web_search 获取摘要后再回答。"
            "若搜索无结果，再说明并基于常识作答。"
        )
    if can_direct:
        return (
            "【回答策略】情感陪伴、歌曲/内容推荐类问题："
            "你可以直接 Final Answer，用自身知识给出贴心、具体的建议（不必强行联网）。"
            "若你希望补充当下流行歌单或平台热榜，可再调用 web_search 与内置建议组合。"
        )
    return (
        "【回答策略】二选一或组合："
        "① 常识、情感、经验类 → 直接 Final Answer；"
        "② 最新资讯、榜单、具体事实不确定 → 调用 web_search。"
    )
