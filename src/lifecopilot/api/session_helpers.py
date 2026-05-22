from lifecopilot.agent.state import ConversationState
from lifecopilot.api.schemas.session import ChatMessageRecord, SessionInfo


def to_session_info(state: ConversationState) -> SessionInfo:
    return SessionInfo(
        session_id=state.session_id,
        user_id=state.user_id,
        message_count=len(state.messages),
        preview=state.preview_text(),
        created_at=state.created_at,
        updated_at=state.updated_at,
    )


def to_message_records(state: ConversationState) -> list[ChatMessageRecord]:
    return [ChatMessageRecord(**m) for m in state.to_message_dicts()]
