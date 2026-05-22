"""Tool wrappers: safe execution and parsing-error handling."""

from __future__ import annotations

import functools
import logging
from collections.abc import Callable
from typing import Any

from pydantic import ValidationError

from lifecopilot.agent.tools.messages import (
    ToolExecutionError,
    ToolInvalidArgsError,
    ToolSuccessMessage,
)

logger = logging.getLogger(__name__)

AGENT_RETRY_USER_MESSAGE = "抱歉，多次尝试后仍未解决问题，请重试。"

_GIVE_UP_MARKERS = (
    "agent stopped",
    "iteration limit",
    "time limit",
    "stopped due to",
)


def is_agent_give_up_output(text: str) -> bool:
    lower = (text or "").lower()
    return any(m in lower for m in _GIVE_UP_MARKERS)


def guard_tool_function(tool_name: str, fn: Callable[..., str]) -> Callable[..., str]:
    @functools.wraps(fn)
    def wrapper(*args: Any, **kwargs: Any) -> str:
        try:
            result = fn(*args, **kwargs)
            if isinstance(result, str) and result.strip().startswith("{"):
                return result
            msg = ToolSuccessMessage(tool_name=tool_name, message="ok", result=result)
            return msg.to_observation()
        except ValidationError as e:
            logger.warning("Tool %s invalid args: %s", tool_name, e)
            return ToolInvalidArgsError.create(tool_name, str(e)).to_observation()
        except TypeError as e:
            logger.warning("Tool %s invalid args: %s", tool_name, e)
            return ToolInvalidArgsError.create(tool_name, str(e)).to_observation()
        except Exception as e:
            logger.warning("Tool %s execution error: %s", tool_name, e)
            return ToolExecutionError.create(tool_name, str(e)).to_observation()

    return wrapper


def create_parsing_error_handler(tool_names: list[str]) -> Callable[[Exception], str]:
    names = ", ".join(tool_names)

    def handle(error: Exception) -> str:
        return (
            f"解析失败: {error}. "
            f"请严格使用 ReAct 格式，Action 必须是 [{names}] 之一，"
            "Action Input 为合法 JSON。"
        )

    return handle
