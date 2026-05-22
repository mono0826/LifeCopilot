from fastapi import APIRouter
from fastapi.responses import StreamingResponse

from lifecopilot.api.chat_service import run_chat, stream_chat_events
from lifecopilot.api.deps import ApiKeyDep, get_or_create_session
from lifecopilot.api.schemas.chat import ChatRequest, ChatResponse

router = APIRouter(prefix="/chat", tags=["chat"])


@router.post("", response_model=ChatResponse)
async def chat(body: ChatRequest, _: ApiKeyDep):
    state = get_or_create_session(body.session_id, body.user_id)
    reply = run_chat(body.message, state)
    return ChatResponse(
        session_id=state.session_id,
        reply=reply,
        metadata={
            "message_count": len(state.messages),
            "mode": "react_agent",
        },
    )


@router.post("/stream")
async def chat_stream(body: ChatRequest, _: ApiKeyDep):
    """SSE 流式对话：事件类型 status / token / done。"""
    state = get_or_create_session(body.session_id, body.user_id)

    async def event_generator():
        async for chunk in stream_chat_events(body.message, state):
            yield chunk

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream; charset=utf-8",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )
