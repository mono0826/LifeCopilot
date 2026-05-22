from fastapi import APIRouter

from lifecopilot.api.chat_service import run_chat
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
