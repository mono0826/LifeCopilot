import os

from lifecopilot.core.config import Settings, reload_settings
from lifecopilot.llm.errors import format_llm_error, is_recoverable_with_mock
from lifecopilot.llm.factory import MockChatModel, create_chat_model, describe_chat_model


def test_mock_when_no_key(monkeypatch):
    monkeypatch.delenv("DEEPSEEK_API_KEY", raising=False)
    reload_settings()
    s = Settings(llm_provider="deepseek", deepseek_api_key="")
    model = create_chat_model(s)
    assert isinstance(model, MockChatModel)
    assert describe_chat_model(model)["type"] == "mock"


def test_mock_provider_explicit():
    s = Settings(llm_provider="mock")
    model = create_chat_model(s)
    assert isinstance(model, MockChatModel)


def test_mock_invoke():
    model = MockChatModel()
    resp = model.invoke("hello")
    assert "[Mock LLM]" in resp.content


def test_format_free_tier_error():
    err = "Error code: 403 - AllocationQuota.FreeTierOnly free tier exhausted"
    msg = format_llm_error(err)
    assert "免费额度" in msg
    assert is_recoverable_with_mock(err)
