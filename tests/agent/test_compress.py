"""Tests for session window auto-compression."""

from lifecopilot.agent.state import ConversationState
from lifecopilot.core.config import reload_settings, Settings


def _make_message(role: str, text: str):
    from langchain_core.messages import AIMessage, HumanMessage

    return HumanMessage(content=text) if role == "user" else AIMessage(content=text)


def test_content_size_empty():
    state = ConversationState(session_id="s1")
    assert state.content_size() == 0
    assert not state.needs_compress()


def test_content_size_counts_chars():
    state = ConversationState(session_id="s1")
    state.add_user_message("你好")
    state.add_ai_message("你好！今天有什么可以帮你的？")
    assert state.content_size() == len("你好") + len("你好！今天有什么可以帮你的？")


def test_needs_compress_with_small_window(monkeypatch):
    monkeypatch.setenv("SESSION_WINDOW_SIZE", "100")
    monkeypatch.setenv("SESSION_COMPRESS_RATIO", "0.5")
    reload_settings()

    state = ConversationState(session_id="s1")
    # 50 chars < 50 threshold → 不触发
    state.add_user_message("A" * 25)
    state.add_ai_message("B" * 25)
    assert not state.needs_compress()

    # 加入更多内容，超过 50 → 触发
    state.add_user_message("C" * 30)
    assert state.needs_compress()


def test_compress_reduces_message_count(monkeypatch):
    monkeypatch.setenv("SESSION_WINDOW_SIZE", "100")
    monkeypatch.setenv("SESSION_COMPRESS_RATIO", "0.5")
    reload_settings()

    state = ConversationState(session_id="s1")
    # 加 6 条消息使内容超阈值
    for i in range(6):
        state.add_user_message(f"用户消息 {i} " * 10)
        state.add_ai_message(f"助手回复 {i} " * 10)

    assert state.needs_compress()
    before = len(state.messages)

    ok = state.compress(summary=None)
    assert ok
    assert len(state.messages) < before
    # 12条(6轮) → 压缩为 1(SystemMessage) + 后1/3(4条) = 5条
    assert len(state.messages) == 5


def test_compress_with_summary(monkeypatch):
    monkeypatch.setenv("SESSION_WINDOW_SIZE", "100")
    monkeypatch.setenv("SESSION_COMPRESS_RATIO", "0.5")
    reload_settings()

    state = ConversationState(session_id="s1")
    for i in range(6):
        state.add_user_message(f"消息 {i} 内容")
        state.add_ai_message(f"回复 {i} 内容")

    ok = state.compress(summary="用户询问了一些测试问题，助手给出了相应回复。")
    assert ok
    # 第一条消息应该是 SystemMessage（摘要）
    assert any("历史摘要" in str(m.content) for m in state.messages)
    assert "测试问题" in str(state.messages[0].content)


def test_compress_noop_when_few_messages():
    state = ConversationState(session_id="s1")
    state.add_user_message("hi")
    state.add_ai_message("hello")

    ok = state.compress()
    assert not ok  # keep >= n 时不应压缩
    assert len(state.messages) == 2


def test_try_auto_compress_below_threshold(monkeypatch):
    monkeypatch.setenv("SESSION_WINDOW_SIZE", "100000")
    monkeypatch.setenv("SESSION_COMPRESS_RATIO", "0.5")
    reload_settings()

    state = ConversationState(session_id="s1")
    state.add_user_message("简短消息")
    state.add_ai_message("简短回复")

    compressed = state.try_auto_compress()
    assert not compressed


def test_to_message_dicts_includes_system_after_compress(monkeypatch):
    monkeypatch.setenv("SESSION_WINDOW_SIZE", "100")
    monkeypatch.setenv("SESSION_COMPRESS_RATIO", "0.5")
    reload_settings()

    state = ConversationState(session_id="s1")
    for i in range(6):
        state.add_user_message(f"消息 {i}")
        state.add_ai_message(f"回复 {i}")

    state.compress(summary="测试摘要")
    dicts = state.to_message_dicts()
    roles = [d["role"] for d in dicts]
    assert "system" in roles  # 压缩后的摘要应为 system 角色
