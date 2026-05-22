import json

from lifecopilot.agent.tools import (
    AGENT_RETRY_USER_MESSAGE,
    ToolInvalidArgsError,
    ToolNotFoundError,
    ToolSuccessMessage,
    guard_tool_function,
    is_agent_give_up_output,
)


def test_tool_success_message_json():
    msg = ToolSuccessMessage(tool_name="t", message="ok", result={"a": 1})
    data = json.loads(msg.to_observation())
    assert data["kind"] == "success"
    assert data["result"]["a"] == 1


def test_tool_not_found_error():
    err = ToolNotFoundError.create("missing", ["a", "b"])
    data = json.loads(err.to_observation())
    assert data["error_type"] == "tool_not_found"


def test_guard_tool_execution_error():
    def broken(city: str) -> str:
        raise ValueError("bad param value")

    wrapped = guard_tool_function("broken_tool", broken)
    data = json.loads(wrapped(city="北京"))
    assert data["kind"] == "error"
    assert data["error_type"] == "tool_execution_error"


def test_tool_invalid_args_message():
    err = ToolInvalidArgsError.create(tool_name="weather_tool", detail="city required")
    data = json.loads(err.to_observation())
    assert data["error_type"] == "tool_invalid_args"


def test_is_agent_give_up_output():
    assert is_agent_give_up_output("Agent stopped due to iteration limit")
    assert not is_agent_give_up_output("今天天气不错")


def test_agent_retry_message():
    assert "重试" in AGENT_RETRY_USER_MESSAGE
