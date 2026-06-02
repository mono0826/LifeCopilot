"""Parse LLM Final Answer into structured output template with fallback.

定义 AgentOutput schema，所有模型输出都按此模板解析。
"""

from __future__ import annotations

import json
import logging
import re
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

logger = logging.getLogger(__name__)

_JSON_BLOCK_RE = re.compile(r"```(?:json)?\s*(\{.*?\})\s*```", re.DOTALL)
_JSON_OBJECT_RE = re.compile(r"\{[^{}]*\}")  # 匹配不嵌套的 {}（单独用于旧逻辑）


class ToolRequest(BaseModel):
    """LLM 请求调用工具的声明。兼容多种常见 JSON 格式（tool/args, name/arguments, tool_name/parameters 等）。"""
    model_config = {"populate_by_name": True}
    tool: str = Field(..., description="工具名称，如 weather_tool / memory_recall")
    args: dict[str, Any] = Field(default_factory=dict, description="工具参数")
    reason: str = Field(default="", description="为什么需要这个工具")

    @model_validator(mode="before")
    @classmethod
    def _normalize_keys(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        key_map = {
            "name": "tool", "tool_name": "tool",
            "arguments": "args", "parameters": "args", "params": "args",
        }
        for old_key, new_key in key_map.items():
            if old_key in data and old_key != new_key and new_key not in data:
                data[new_key] = data.pop(old_key)
        return data


class MemoryItem(BaseModel):
    """一条需要保存或更新的用户记忆。"""
    key: str = Field(
        default="",
        description="不重复的标识 key，用于精准更新。例如姓名分类下可用'user_name'和'assistant_name'区分",
    )
    category: str = Field(
        ...,
        description="信息类别：姓名/年龄/性别/联系方式/地址/生日/偏好/情绪/工作/习惯/健康/禁忌/其他",
    )
    content: str = Field(
        ...,
        description="要保存的具体信息内容",
    )
    action: Literal["save", "update"] = Field(
        default="save",
        description="save=新增, update=更新已有信息（如情绪从难过→开心）",
    )
    keep_history: bool = Field(
        default=False,
        description="true=随时间变化的信息（情绪/健康/工作等），每次保存带时间戳，不覆盖旧记录；false=全局静态信息（姓名/偏好等），只保留最新值",
    )


class AgentOutput(BaseModel):
    """统一的助手回复模板。

    所有 LLM 最终输出都应解析为此结构，保证前后端数据格式一致。
    """

    content: str = Field(
        ...,
        description="Markdown 格式的主要回复内容；如果 tool_request 不为空则为思考过程",
        examples=["**北京**今天 20～28°C，多云 ☁️，适合外出。"],
    )
    reply_type: Literal["answer", "error", "tool_result", "follow_up"] = Field(
        default="answer",
        description="回复类型：answer 正常回答 / error 错误 / tool_result 工具结果 / follow_up 追问",
    )
    follow_up: list[str] | None = Field(
        default=None,
        description="可选的后继建议问题（2～3 个短句）",
        examples=[["明天呢？", "这周天气趋势如何？"]],
    )
    importance: int = Field(
        default=1,
        description="用户输入的重要性评分（1-5），1=闲聊/无关 2=日常 3=一般 4=重要 5=紧急",
        ge=1,
        le=5,
        examples=[1],
    )
    tool_request: ToolRequest | None = Field(
        default=None,
        description="如需调用工具则填写此字段，无需工具为 null",
    )
    metadata: dict[str, Any] = Field(
        default_factory=dict,
        description="额外元数据（工具名、来源等）",
    )
    memory: list[MemoryItem] | None = Field(
        default=None,
        description="如需保存/更新用户信息时填写，无需保存时 null",
    )

    @field_validator("importance")
    @classmethod
    def _check_importance_range(cls, v: int) -> int:
        if v < 1 or v > 5:
            return max(1, min(5, v))
        return v


def parse_output(raw: str) -> AgentOutput:
    """将 LLM 原始回复解析为 AgentOutput。

    解析优先级：
    1. JSON 代码块 ```json {…} ```
    2. 行内 JSON 对象 {…}
    3. 纯文本（fallback）

    解析失败时返回 content=raw_text 的 answer 类型。
    """
    if not raw or not raw.strip():
        return AgentOutput(content="（空回复）", reply_type="error")

    text = raw.strip()

    # 1. 尝试从 ```json 代码块中提取
    block_match = _JSON_BLOCK_RE.search(text)
    if block_match:
        try:
            return _json_to_output(block_match.group(1))
        except Exception as e:
            logger.debug("JSON block parse failed: %s", e)

    # 2. 尝试解析整个文本为 JSON
    if text.startswith("{"):
        try:
            return _json_to_output(text)
        except Exception as e:
            logger.debug("Direct JSON parse failed: %s", e)

    # 3. 尝试提取第一个最外层 JSON 对象（支持嵌套 {}）
    brace_start = text.find("{")
    if brace_start >= 0:
        depth = 0
        for i in range(brace_start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return _json_to_output(text[brace_start:i+1])
                    except Exception as e:
                        logger.debug("Nested JSON parse failed: %s", e)
                    break

    # 4. 纯文本 fallback
    return AgentOutput(content=text, reply_type="answer")


def _json_to_output(text: str) -> AgentOutput:
    data = json.loads(text)
    if not isinstance(data, dict):
        raise ValueError("JSON root must be an object")
    return AgentOutput.model_validate(data)


def format_output_template() -> str:
    """返回输出格式说明，嵌入到系统提示词中。"""
    return (
        '请严格按照以下 JSON 结构回复：\n'
        '{"content": "你的回答或思考", '
        '"reply_type": "answer", '
        '"follow_up": ["追问1", "追问2"], '
        '"importance": 3, '
        '"tool_request": null, '
        '"memory": [{"category": "偏好", "content": "喜欢古风音乐", "action": "save"}]}\n\n'
        "字段说明：\n"
        "- content: 你的回答（Markdown 格式）\n"
        "- reply_type: answer（正常回答）/ error（错误）/ tool_result（工具结果）/ follow_up（反问）\n"
        "- follow_up: 从用户视角写的追问，如「给我推荐开心的歌」而非「要不要推荐歌」\n"
        "- importance: 用户输入的重要性（1-5），1=闲聊 2=日常 3=一般 4=重要 5=紧急\n"
        '- tool_request: 如需工具则填写，无需工具填 null\n'
        "- memory: **重要 — 用户有值得记住的信息时填写**，无需保存时 null\n"
        "  memory 数组每项：\n"
        "  - category: 信息类别（姓名/年龄/性别/联系方式/地址/生日/偏好/情绪/习惯/工作/健康/禁忌/其他）\n"
        "  - content: 具体信息内容\n"
        "  - action: save（新增）/ update（更新，如情绪从难过→开心）\n"
        "  需要保存的用户信息包括但不限于：\n"
        "  - 个人资料：姓名、年龄、性别、城市、职业\n"
        "  - 偏好喜好：喜欢的音乐/食物/电影/颜色/风格\n"
        "  - 行为习惯：作息时间、运动习惯、饮食习惯\n"
        "  - 日常情绪：当前心情、压力状态、情感状态\n"
        "  - 工作状态：工作内容、项目进展、职业规划\n"
        "  - 健康信息：身体状况、过敏、禁忌\n"
        "  - 社交关系：家人、朋友、重要关系\n"
        "  - 重要日期：生日、纪念日、日程\n"
        "  注意：如果用户之前提到的信息有变化（例如昨天心情不好今天好了），请用 update 更新。\n"
    )
