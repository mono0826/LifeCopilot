"""Structured tool call / error messages for ReAct Observation feedback."""

from __future__ import annotations

import json
from typing import Any, Literal

from pydantic import BaseModel, Field


class ToolMessageBase(BaseModel):
    kind: Literal["success", "error"]
    tool_name: str | None = None
    message: str

    def to_observation(self) -> str:
        return json.dumps(self.model_dump(exclude_none=True), ensure_ascii=False)


class ToolSuccessMessage(ToolMessageBase):
    kind: Literal["success"] = "success"
    result: Any = None


class ToolErrorMessage(ToolMessageBase):
    kind: Literal["error"] = "error"
    error_type: str
    hint: str | None = None


class ToolNotFoundError(ToolErrorMessage):
    error_type: str = "tool_not_found"

    @classmethod
    def create(cls, tool_name: str, available: list[str]) -> ToolNotFoundError:
        return cls(
            tool_name=tool_name,
            message=f"未知工具: {tool_name}",
            hint=f"可用工具: {', '.join(available)}",
        )


class ToolInvalidArgsError(ToolErrorMessage):
    error_type: str = "tool_invalid_args"

    @classmethod
    def create(cls, tool_name: str, detail: str) -> ToolInvalidArgsError:
        return cls(
            tool_name=tool_name,
            message=f"参数无效: {detail}",
            hint="请检查 Action Input 是否为合法 JSON，且字段类型与工具说明一致。",
        )


class ToolExecutionError(ToolErrorMessage):
    error_type: str = "tool_execution_error"

    @classmethod
    def create(cls, tool_name: str, detail: str) -> ToolExecutionError:
        return cls(
            tool_name=tool_name,
            message=f"工具执行失败: {detail}",
            hint="请修正参数或换用其他工具后重试。",
        )
