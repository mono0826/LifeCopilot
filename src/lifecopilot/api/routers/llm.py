"""LLM status routes (step 3 verification)."""

from fastapi import APIRouter, HTTPException

from lifecopilot.api.schemas.llm import LlmStatusResponse
from lifecopilot.core.config import get_settings
from lifecopilot.llm.factory import create_chat_model, describe_chat_model

router = APIRouter(prefix="/llm", tags=["llm"])


@router.get("/status", response_model=LlmStatusResponse)
async def llm_status() -> LlmStatusResponse:
    """查看当前配置的 LLM 提供方与实例类型（不发起真实推理）。"""
    settings = get_settings()
    model = create_chat_model(settings)
    info = describe_chat_model(model)
    return LlmStatusResponse(
        provider=settings.llm_provider,
        model_type=info["type"],
        model_name=info["model"],
        has_openai_key=bool(settings.openai_api_key),
        has_deepseek_key=bool(settings.deepseek_api_key),
    )


@router.post("/probe")
async def llm_probe(message: str = "你好"):
    """发送一条测试消息，验证 LLM 是否可用（开发调试用）。"""
    settings = get_settings()
    if not settings.is_development:
        raise HTTPException(status_code=404, detail="Only available in development")
    from langchain_core.messages import HumanMessage

    from lifecopilot.llm.errors import format_llm_error

    model = create_chat_model(settings)
    try:
        resp = model.invoke([HumanMessage(content=message)])
        content = resp.content if hasattr(resp, "content") else str(resp)
        return {"ok": True, "reply": content}
    except Exception as e:
        return {"ok": False, "error": format_llm_error(e)}
