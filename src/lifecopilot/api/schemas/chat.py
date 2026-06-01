from typing import Any

from pydantic import BaseModel, Field


class ChatRequest(BaseModel):
    message: str = Field(..., min_length=1, description="用户消息")
    session_id: str | None = Field(None, description="会话 ID，为空则创建新会话")
    user_id: str = Field("default", description="用户标识")


class ChatResponse(BaseModel):
    session_id: str
    reply: str
    metadata: dict = Field(default_factory=dict)
    structured: dict[str, Any] | None = Field(
        default=None,
        description="结构化的 AgentOutput 数据（reply_type / follow_up 等）",
    )
