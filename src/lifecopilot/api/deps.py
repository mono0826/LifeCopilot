"""FastAPI dependencies and in-memory session store."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import Depends

from lifecopilot.agent.state import ConversationState
from lifecopilot.api.middleware.auth import verify_api_key

_sessions: dict[str, ConversationState] = {}


def get_session_store() -> dict[str, ConversationState]:
    return _sessions


def create_session(user_id: str = "default") -> ConversationState:
    session_id = str(uuid.uuid4())
    state = ConversationState(session_id=session_id, user_id=user_id)
    # 创建会话时自动加载全局信息
    try:
        from lifecopilot.memory import get_memory_service
        svc = get_memory_service(user_id)
        global_info = svc.get_global()
        if global_info:
            items = [f"- {k}：{v}" for k, v in global_info.items()]
            ctx = "\n【我知道的关于你的信息】\n" + "\n".join(items)
            state.metadata["_global_info"] = ctx
            print(f"load global info for session {session_id} user {user_id}:\n{ctx}")
    except Exception:
        pass
    _sessions[session_id] = state
    return state


def get_or_create_session(session_id: str | None, user_id: str) -> ConversationState:
    if session_id and session_id in _sessions:
        state = _sessions[session_id]
        if user_id and state.user_id != user_id:
            state.user_id = user_id
        return state
    state = create_session(user_id)
    return state


ApiKeyDep = Annotated[str, Depends(verify_api_key)]
