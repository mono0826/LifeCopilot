"""将 LLM API 异常转为用户可读的中文说明。"""

from __future__ import annotations

import re


def format_llm_error(error: str | BaseException) -> str:
    text = str(error)
    lower = text.lower()

    if "allocationquota.freetieronly" in lower or (
        "free tier" in lower and "exhausted" in lower
    ):
        return (
            "通义千问（DashScope）免费额度已用尽。\n\n"
            "可选：1) 百炼控制台关闭「仅使用免费额度」并开通按量付费；"
            "2) 改用 openai；3) 临时 LIFECOPILOT_LLM_PROVIDER=mock。"
        )

    if "insufficient_quota" in lower or "exceeded your current quota" in lower:
        return "模型 API 余额或配额不足，请检查账户充值或更换提供商。"

    if "invalid_api_key" in lower or "incorrect api key" in lower:
        return "API Key 无效，请检查 .env 中的密钥。"

    if "rate limit" in lower or "429" in text:
        return "请求过于频繁，请稍后再试。"

    if "403" in text:
        return "模型 API 返回 403，多为配额或权限限制，请检查控制台设置。"

    if len(text) > 400 or "error code:" in lower:
        code = _extract_code(text)
        hint = f"（HTTP {code}）" if code else ""
        return f"模型 API 调用失败{hint}，请检查密钥、额度与 LIFECOPILOT_LLM_PROVIDER 配置。"

    return f"模型调用失败：{text[:300]}"


def is_recoverable_with_mock(error: str | BaseException) -> bool:
    text = str(error).lower()
    markers = (
        "allocationquota",
        "free tier",
        "insufficient_quota",
        "invalid_api_key",
        "403",
        "401",
        "429",
    )
    return any(m in text for m in markers)


def _extract_code(text: str) -> str | None:
    m = re.search(r"Error code:\s*(\d+)", text, re.I)
    return m.group(1) if m else None
