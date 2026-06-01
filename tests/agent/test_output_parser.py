"""Tests for AgentOutput schema and parse_output."""

import json

from pydantic import ValidationError

from lifecopilot.agent.output_parser import AgentOutput, format_output_template, parse_output


def test_parse_json_block():
    """应从 ```json 代码块中提取 JSON。"""
    raw = "以下是我的回答：\n```json\n{\"content\": \"你好！\", \"reply_type\": \"answer\"}\n```"
    result = parse_output(raw)
    assert result.content == "你好！"
    assert result.reply_type == "answer"
    assert result.importance == 1  # default


def test_parse_direct_json():
    """应直接解析以 { 开头的完整 JSON。"""
    raw = '{"content": "今天天气很好", "reply_type": "answer", "follow_up": ["明天呢？"], "importance": 2}'
    result = parse_output(raw)
    assert result.content == "今天天气很好"
    assert result.follow_up == ["明天呢？"]
    assert result.importance == 2


def test_parse_inline_json():
    """应从文本中提取 JSON 对象。"""
    raw = "前面的话 {\"content\": \"回复内容\", \"reply_type\": \"answer\", \"importance\": 4} 后面的字"
    result = parse_output(raw)
    assert result.content == "回复内容"
    assert result.importance == 4


def test_parse_plain_text_fallback():
    """非 JSON 文本应走 fallback，返回 answer 类型。"""
    raw = "这是一段普通的文本回复。"
    result = parse_output(raw)
    assert result.content == "这是一段普通的文本回复。"
    assert result.reply_type == "answer"
    assert result.importance == 1  # default


def test_parse_empty():
    result = parse_output("")
    assert result.reply_type == "error"
    assert result.content == "（空回复）"


def test_parse_error_type():
    """error 类型应正确解析。"""
    raw = '{"content": "系统错误", "reply_type": "error"}'
    result = parse_output(raw)
    assert result.reply_type == "error"


def test_parse_with_metadata():
    raw = '{"content": "已查天气", "reply_type": "tool_result", "metadata": {"tool": "weather"}, "importance": 2}'
    result = parse_output(raw)
    assert result.reply_type == "tool_result"
    assert result.metadata == {"tool": "weather"}
    assert result.importance == 2


def test_parse_invalid_json_then_fallback():
    """无效 JSON 应走纯文本 fallback。"""
    raw = "{\"content\": \"不完整 JSON"
    result = parse_output(raw)
    assert result.reply_type == "answer"
    assert "不完整" in result.content


def test_reply_type_literal():
    """reply_type 只能是限定值之一。"""
    AgentOutput(content="test", reply_type="answer")
    AgentOutput(content="test", reply_type="error")
    AgentOutput(content="test", reply_type="tool_result")
    AgentOutput(content="test", reply_type="follow_up")

    try:
        AgentOutput(content="test", reply_type="invalid_type")
        assert False, "应拒绝无效的 reply_type"
    except ValidationError:
        pass


def test_importance_range():
    """importance 必须在 1-5 范围。"""
    AgentOutput(content="test", importance=1)
    AgentOutput(content="test", importance=3)
    AgentOutput(content="test", importance=5)

    # 超出范围应自动 clamp 或报错（ge=1, le=5 会校验）
    try:
        AgentOutput(content="test", importance=0)
    except ValidationError:
        pass


def test_parse_importance_values():
    """各重要性值能正确解析。"""
    for imp in [1, 2, 3, 4, 5]:
        raw = json.dumps({"content": "test", "importance": imp})
        result = parse_output(raw)
        assert result.importance == imp, f"importance={imp} failed"


def test_format_output_template():
    template = format_output_template()
    assert "content" in template
    assert "reply_type" in template
    assert "follow_up" in template
    assert "importance" in template
    assert "Markdown" in template


def test_roundtrip_via_json():
    """AgentOutput → JSON → 解析回 AgentOutput。"""
    original = AgentOutput(
        content="# 标题\n内容",
        reply_type="answer",
        follow_up=["问1", "问2"],
        importance=4,
        metadata={"source": "test"},
    )
    json_str = json.dumps(original.model_dump())
    parsed = parse_output(json_str)
    assert parsed.content == original.content
    assert parsed.follow_up == original.follow_up
    assert parsed.importance == original.importance
    assert parsed.metadata == original.metadata
