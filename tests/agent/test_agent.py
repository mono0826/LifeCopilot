from lifecopilot.agent.react_agent import LifeCopilotAgent
from lifecopilot.agent.state import ConversationState
from lifecopilot.agent.tools_registry import build_tools
from lifecopilot.core.config import Settings, reload_settings


def test_tools_registry_has_core_tools():
    tools = build_tools("test-user")
    names = {t.name for t in tools}
    assert "weather_tool" in names
    assert "web_search" in names
    weather = next(t for t in tools if t.name == "weather_tool")
    out = weather.invoke({"city": "上海"})
    assert "上海" in out or "stub" in out


def test_agent_mock_run():
    reload_settings()
    agent = LifeCopilotAgent(user_id="u1")
    state = ConversationState(session_id="s1", user_id="u1")
    reply = agent.run("你好", state)
    assert reply
    assert len(state.messages) == 2


def test_agent_executor_when_configured():
    s = Settings(llm_provider="mock")
    agent = LifeCopilotAgent(user_id="default")
    agent.settings = s
    agent.llm = __import__(
        "lifecopilot.llm.factory", fromlist=["MockChatModel"]
    ).MockChatModel()
    assert agent._uses_mock()
