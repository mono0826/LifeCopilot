from fastapi import APIRouter, HTTPException, Query

from lifecopilot.api.deps import ApiKeyDep, create_session, get_session_store
from lifecopilot.api.schemas.session import (
    SessionCreateRequest,
    SessionCreateResponse,
    SessionDetailResponse,
    SessionListResponse,
)
from lifecopilot.api.session_helpers import to_message_records, to_session_info

router = APIRouter(prefix="/session", tags=["session"])


@router.post("", response_model=SessionCreateResponse)
async def create_new_session(body: SessionCreateRequest, _: ApiKeyDep):
    state = create_session(body.user_id)
    return SessionCreateResponse(session_id=state.session_id, user_id=state.user_id)


@router.get("/{session_id}", response_model=SessionDetailResponse)
async def get_session(session_id: str, _: ApiKeyDep):
    store = get_session_store()
    if session_id not in store:
        raise HTTPException(status_code=404, detail="Session not found")
    s = store[session_id]
    info = to_session_info(s)
    return SessionDetailResponse(**info.model_dump(), messages=to_message_records(s))


@router.get("", response_model=SessionListResponse)
async def list_sessions(
    _: ApiKeyDep,
    user_id: str | None = Query(None, description="按用户 ID 筛选"),
):
    store = get_session_store()
    sessions = [to_session_info(s) for s in store.values()]
    if user_id:
        sessions = [x for x in sessions if x.user_id == user_id]
    sessions.sort(key=lambda x: x.updated_at, reverse=True)
    return SessionListResponse(sessions=sessions)


@router.delete("/{session_id}")
async def delete_session(session_id: str, _: ApiKeyDep):
    store = get_session_store()
    if session_id not in store:
        raise HTTPException(status_code=404, detail="Session not found")
    del store[session_id]
    return {"deleted": session_id}
