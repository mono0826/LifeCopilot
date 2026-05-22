from datetime import datetime

from pydantic import BaseModel, Field


class ChatMessageRecord(BaseModel):
    role: str
    content: str


class SessionInfo(BaseModel):
    session_id: str
    user_id: str
    message_count: int
    preview: str = ""
    created_at: datetime
    updated_at: datetime


class SessionCreateRequest(BaseModel):
    user_id: str = "default"


class SessionCreateResponse(BaseModel):
    session_id: str
    user_id: str


class SessionListResponse(BaseModel):
    sessions: list[SessionInfo]


class SessionDetailResponse(SessionInfo):
    messages: list[ChatMessageRecord] = Field(default_factory=list)
