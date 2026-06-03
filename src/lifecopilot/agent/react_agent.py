"""Hybrid agent: two-step for simple queries, ReAct for complex ones."""

from __future__ import annotations

import json
import logging
from collections.abc import AsyncIterator
from functools import lru_cache
from pathlib import Path
from typing import Any

import yaml
from langchain_classic.agents import AgentExecutor, create_react_agent
from langchain_core.messages import HumanMessage, SystemMessage
from langchain_core.prompts import PromptTemplate

from lifecopilot.agent.output_parser import AgentOutput, ToolRequest, parse_output
from lifecopilot.agent.routing import get_strategy_hint
from lifecopilot.agent.state import ConversationState
from lifecopilot.agent.streaming import stream_direct, stream_react
from lifecopilot.agent.tools_registry import build_tools
from lifecopilot.agent.tools.guard import (
    AGENT_RETRY_USER_MESSAGE,
    create_parsing_error_handler,
    is_agent_give_up_output,
)
from lifecopilot.core.config import CONFIG_DIR, get_settings
from lifecopilot.llm.errors import format_llm_error, is_recoverable_with_mock
from lifecopilot.llm.factory import MockChatModel, create_chat_model
from lifecopilot.memory import get_memory_service

logger = logging.getLogger(__name__)

# ---- 两步骤模板 ----

SYSTEM_TEMPLATE = """{system}

{strategy_hint}

对话历史:
{chat_history}

用户: {input}"""

TOOL_CONTEXT_TEMPLATE = """工具 "{tool_name}" 已执行完成，返回结果：
{tool_result}

请根据工具结果给出最终回答（JSON 格式）。"""

# ---- ReAct 模板 ----

REACT_TEMPLATE = """{system}

你有以下工具:
{tools}

工具名称: {tool_names}

使用以下格式:

Question: 需要回答的输入问题
Thought: 你应该思考要做什么
Action: 要采取的行动，必须是 [{tool_names}] 之一
Action Input: 行动的输入
Observation: 行动的结果（可能是 JSON，含 kind/error_type/hint，出错时请按 hint 修正后重试）
... (Thought/Action/Action Input/Observation 可重复，最多 {max_iterations} 次)
Thought: 我现在知道最终答案了
Final Answer: 对原始问题的最终回答

开始!

{strategy_hint}

对话历史:
{chat_history}

Question: {input}
Thought:{agent_scratchpad}"""




class LifeCopilotAgent:
    def __init__(self, user_id: str = "default"):
        self.user_id = user_id
        self.settings = get_settings()
        self.llm = create_chat_model(self.settings)
        self.tools = build_tools(user_id)
        self._tool_map = {t.name: t for t in self.tools}
        self._tool_names = [t.name for t in self.tools]
        self._max_iterations = self.settings.agent_max_iterations
        system = self._load_system_prompt()
        self.prompt = PromptTemplate(
            template=REACT_TEMPLATE,
            input_variables=["input", "agent_scratchpad", "chat_history", "strategy_hint"],
            partial_variables={
                "tools": "\n".join(f"{t.name}: {t.description}" for t in self.tools),
                "tool_names": ", ".join(self._tool_names),
                "system": system,
                "max_iterations": str(self._max_iterations),
            },
        )
        self._executor: AgentExecutor | None = None

    def _load_system_prompt(self) -> str:
        path = CONFIG_DIR / "prompts" / "react_agent.yaml"
        if path.exists():
            with path.open(encoding="utf-8") as f:
                data = yaml.safe_load(f) or {}
            system = data.get("system", "你是 LifeCopilot 生活助手。")
        else:
            system = "你是 LifeCopilot 生活助手。"

        # 动态注入工具列表
        tool_lines = [f'  - {t.name}：{t.description.split("。")[0] if t.description else t.name}' for t in self.tools]
        tool_names_str = " | ".join(t.name for t in self.tools)
        system = system.replace("{tool_list}", "可用工具：\n" + "\n".join(tool_lines))
        system = system.replace("{tool_names}", tool_names_str)
        return system

    def _uses_mock(self) -> bool:
        return isinstance(self.llm, MockChatModel) or self.settings.llm_provider.lower() == "mock"

    @property
    def executor(self) -> AgentExecutor:
        if self._executor is None:
            agent = create_react_agent(self.llm, self.tools, self.prompt)
            cfg = self.settings.yaml_config.get("agent", {})
            parse_handler = create_parsing_error_handler(self._tool_names)
            self._executor = AgentExecutor(
                agent=agent,
                tools=self.tools,
                verbose=bool(cfg.get("verbose", False)),
                max_iterations=self._max_iterations,
                max_execution_time=self.settings.agent_max_execution_time,
                early_stopping_method=self.settings.agent_early_stopping_method,
                handle_parsing_errors=parse_handler,
            )
        return self._executor

    # ==================== 两步骤 ====================

    def _llm_call(self, system: str, history: str, message: str, strategy_hint: str = "") -> str:
        text = SYSTEM_TEMPLATE.format(system=system, strategy_hint=strategy_hint, chat_history=history or "（无历史）", input=message)
        resp = self.llm.invoke([HumanMessage(content=text)])
        return resp.content if hasattr(resp, "content") else str(resp)

    def _run_tool(self, tool_name: str, args: dict) -> str:
        tool = self._tool_map.get(tool_name)
        if not tool:
            return json.dumps({"kind": "error", "hint": f"未知工具: {tool_name}"}, ensure_ascii=False)
        # LLM 可能传错参数名或空参数
        if tool_name == "memory_recall":
            if not args:
                args = {"query": "个人信息 姓名 偏好 用户信息"}
            elif "query" not in args:
                # 兼容 LLM 传了 key/name 等字段名
                val = args.get("key") or args.get("name") or args.get("tool") or ""
                args = {"query": val or "个人信息"}
        try:
            result = tool.invoke(args)
            return str(result)
        except Exception as e:
            logger.exception("Tool %s failed", tool_name)
            return json.dumps({"kind": "error", "hint": str(e)[:200]}, ensure_ascii=False)

    def _run_two_step(self, message: str, history: str, strategy_hint: str, global_ctx: str = "") -> AgentOutput:
        """两步法：LLM 决定 → 如有工具则执行 → LLM 最终回答。"""
        system = self._load_system_prompt() + global_ctx
        raw1 = self._llm_call(system, history, message, strategy_hint)
        parsed1 = parse_output(raw1)
        logger.info("Step1: importance=%d tool_request=%s", parsed1.importance, parsed1.tool_request is not None)

        if parsed1.tool_request:
            req = parsed1.tool_request
            logger.info("Tool requested: %s args=%s", req.tool, req.args)
            tool_result = self._run_tool(req.tool, req.args)
            context = TOOL_CONTEXT_TEMPLATE.format(tool_name=req.tool, tool_result=tool_result[:2000])
            raw2 = self._llm_call(system, history, f"{message}\n\n{context}", strategy_hint)
            parsed2 = parse_output(raw2)
            logger.info("Step2: importance=%d", parsed2.importance)
            return parsed2
        return parsed1

    # ==================== ReAct（高重要性） ====================

    def _run_react(self, message: str, history: str, strategy_hint: str) -> AgentOutput:
        """ReAct 循环：LLM 反复思考→行动→观察。"""
        try:
            result = self.executor.invoke({
                "input": message,
                "chat_history": history or "（无历史）",
                "strategy_hint": strategy_hint,
            })
            output = result.get("output", str(result))
            if is_agent_give_up_output(output):
                logger.warning("ReAct exhausted %s iterations", self._max_iterations)
                return AgentOutput(content=AGENT_RETRY_USER_MESSAGE, reply_type="error")
            parsed = parse_output(output)
            return parsed
        except Exception as e:
            logger.exception("ReAct failed: %s", e)
            err = format_llm_error(e) if is_recoverable_with_mock(e) else AGENT_RETRY_USER_MESSAGE
            return AgentOutput(content=err, reply_type="error", importance=5)

    # ==================== 同步接口 ====================

    def run(self, message: str, state: ConversationState) -> str:
        history = state.history_text()
        strategy_hint = get_strategy_hint(message)

        if self._uses_mock():
            raw = self._run_direct(message, history, strategy_hint)
            parsed = parse_output(raw)
        else:
            global_ctx = state.metadata.get("_global_info", "")
            parsed = self._run_two_step(message, history, strategy_hint, global_ctx)

        self._print_structured(message, parsed)
        self._auto_save_memory(message, parsed)
        state.add_user_message(message)
        state.add_ai_message(parsed.content)
        return parsed.content

    # ==================== 流式接口 ====================

    async def astream_run(
        self, message: str, state: ConversationState
    ) -> AsyncIterator[dict[str, Any]]:
        history = state.history_text()
        strategy_hint = get_strategy_hint(message)
        yield {"type": "session", "session_id": state.session_id}

        if self._uses_mock():
            yield {"type": "status", "content": "生成回复中…"}
            tokens = []
            async for event in stream_direct(self, message, history, strategy_hint):
                if event.get("type") == "token":
                    tokens.append(str(event.get("content", "")))
                yield event
            reply_text = "".join(tokens)
            state.add_user_message(message)
            state.add_ai_message(reply_text)
            yield {"type": "done", "session_id": state.session_id, "reply": reply_text, "metadata": {"mode": "mock"}}
            return

        # 先走两步骤第一轮（获取重要性 + 判断是否需要工具）
        global_ctx = state.metadata.get("_global_info", "")
        system = self._load_system_prompt() + global_ctx
        try:
            yield {"type": "status", "content": "思考中…"}
            raw1 = await self._async_llm_call(system, history, message, strategy_hint)
            parsed1 = parse_output(raw1)

            # === 两步骤流式 ===
            if parsed1.tool_request:
                req = parsed1.tool_request
                yield {"type": "status", "content": _tool_status_label(req.tool)}
                tool_result = self._run_tool(req.tool, req.args)
                yield {"type": "status", "content": "整理回答…"}
                context = TOOL_CONTEXT_TEMPLATE.format(tool_name=req.tool, tool_result=tool_result[:2000])
                raw2 = await self._async_llm_call(system, history, f"{message}\n\n{context}", strategy_hint)
                parsed2 = parse_output(raw2)
                display_text = parsed2.content
                self._print_structured(message, parsed2, req.tool)
                self._auto_save_memory(message, parsed2)
            else:
                display_text = parsed1.content
                self._print_structured(message, parsed1)
                self._auto_save_memory(message, parsed1)

            yield {"type": "status", "content": ""}
            from lifecopilot.agent.stream_events import chunk_text
            async for piece in chunk_text(display_text, size=6, delay=0.01):
                yield {"type": "token", "content": piece}
            state.add_user_message(message)
            state.add_ai_message(display_text)
            yield {
                "type": "done", "session_id": state.session_id, "reply": display_text,
                "metadata": {"mode": "two_step"},
                "structured": parsed1.model_dump(exclude_none=True),
            }
        except Exception as e:
            logger.exception("astream two-step failed: %s", e)
            err = format_llm_error(e) if is_recoverable_with_mock(e) else AGENT_RETRY_USER_MESSAGE
            yield {"type": "token", "content": err}
            yield {"type": "done", "session_id": state.session_id, "reply": err, "metadata": {"error": True}}

    # ==================== 辅助 ====================

    async def _async_llm_call(self, system: str, history: str, message: str, strategy_hint: str = "") -> str:
        text = SYSTEM_TEMPLATE.format(system=system, strategy_hint=strategy_hint, chat_history=history or "（无历史）", input=message)
        resp = await self.llm.ainvoke([HumanMessage(content=text)])
        return resp.content if hasattr(resp, "content") else str(resp)

    def _run_direct(self, message: str, history: str, strategy_hint: str) -> str:
        system = self._load_system_prompt()
        if self._uses_mock():
            system += "\n当前为 mock 模式，工具不可用，请基于内置知识简短回复（无法联网搜索）。"
        parts = [system, strategy_hint]
        if history:
            parts.append(f"对话历史:\n{history}")
        parts.append(f"用户: {message}")
        try:
            resp = self.llm.invoke(
                [SystemMessage(content=parts[0]), HumanMessage(content="\n\n".join(parts[1:]))]
            )
            return resp.content if hasattr(resp, "content") else str(resp)
        except Exception as e:
            return format_llm_error(e)

    # ==================== 终端打印 & 自动保存 ====================

    def _load_memory_context(self) -> str:
        """加载全局静态信息作为 LLM 上下文，让 LLM 知道已有的固定信息。"""
        try:
            svc = get_memory_service(self.user_id)
            info = svc.get_global()
            if info:
                items = [f"- {k}：{v}" for k, v in info.items()]
                return (
                    "\n【我知道的关于你的信息】\n" + "\n".join(items) +
                    "\n如以上信息有变化，请在 memory 中填写 action: update。"
                )
        except Exception:
            pass
        return ""

    def _auto_save_memory(self, message: str, parsed: AgentOutput) -> None:
        """处理 LLM 声明的记忆保存/更新，并更新知识图谱。"""
        if not parsed.memory:
            return
        svc = get_memory_service(self.user_id)
        saved_items = []
        for item in parsed.memory:
            try:
                action = "update" if item.action == "update" else "save"
                tags = [item.category, "个人信息"]
                text = f"{item.category}：{item.content}"
                svc.save_memory(text, tags=tags, source=f"llm_{action}", keep_history=item.keep_history, key=item.key)
                saved_items.append({"category": item.category, "content": item.content, "action": action, "key": item.key})
                act_label = "更新" if action == "update" else "保存"
                history_label = " 历史" if item.keep_history else ""
                print(f"  [记忆{history_label} {act_label}] {item.category}: {item.content[:60]}")
            except Exception as e:
                logger.warning("Memory save failed for %s: %s", item.category, e)

        # 更新知识图谱
        if saved_items and not self._uses_mock():
            try:
                from lifecopilot.agent.knowledge_graph import update_graph
                update_graph(self.llm, self.user_id, saved_items)
            except Exception as e:
                logger.debug("Graph update failed: %s", e)

        # 每 5 次保存触发一次总结归档
        if svc.needs_summary() and not self._uses_mock():
            self._summarize_memory(svc)

    def _summarize_memory(self, svc) -> None:
        return # 先关闭总结功能，后续优化后再打开
        """后台异步总结归档，不阻塞主流程。"""
        import threading
        items = []
        for v in (svc._all_local() or {}).values():
            text = v.get("text", "")
            if text and not text.startswith("__"):
                items.append(f"- {text}")
        if len(items) < 3:
            return
        t = threading.Thread(target=self._do_summarize, args=(items, svc), daemon=True)
        t.start()

    def _do_summarize(self, items: list[str], svc) -> None:
        """在线程中执行 LLM 总结。"""
        try:
            prompt = (
                "以下是保存的用户信息列表，请按类别总结归档，输出 JSON：\n"
                + "\n".join(items) +
                '\n\n输出格式：{"profile": {"姓名": "", "年龄": "", ...}, "preferences": [...], "emotions": [...], "work": [...], "health": [...], "habits": [...], "other": [...]}'
                '\n每项只保留关键信息，去重合并，按时间排序。'
            )
            resp = self.llm.invoke([HumanMessage(content=prompt)])
            raw = resp.content if hasattr(resp, "content") else str(resp)
            import json, re
            m = re.search(r"\{.*\}", raw, re.DOTALL)
            if m:
                summary = json.loads(m.group(0))
                svc.set_summary(summary)
                print(f"  [记忆 总结] {len(items)} 条信息已归档")
        except Exception as e:
            logger.debug("Memory summarize failed: %s", e)

    @staticmethod
    def _print_structured(message: str, parsed: AgentOutput, tool: str | None = None) -> None:
        imp_labels = {1: "闲聊", 2: "日常", 3: "一般", 4: "重要", 5: "紧急"}
        imp_label = imp_labels.get(parsed.importance, str(parsed.importance))
        preview = parsed.content[:120].replace("\n", " ")
        def _safe(text: str) -> str:
            return text.encode("gbk", errors="replace").decode("gbk", errors="replace")
        print()
        print("=" * 60)
        print(f"  [用户]     {_safe(message[:80])}")
        print(f"  [类型]     {parsed.reply_type}")
        print(f"  [重要性]   {parsed.importance} - {imp_label}")
        if tool:
            print(f"  [工具]     {tool}")
        print(f"  [内容]     {_safe(preview)}...")
        if parsed.follow_up:
            qs = " | ".join(parsed.follow_up)
            print(f"  [追问]     {_safe(qs)}")
        print("=" * 60)
        print()


_TOOL_LABELS = {
    "weather_tool": "正在查询天气…",
    "web_search": "正在联网搜索…",
    "plan_diet": "正在规划饮食…",
    "recommend_items": "正在推荐…",
}


def _tool_status_label(name: str) -> str:
    return _TOOL_LABELS.get(name, f"正在调用 {name}…")


@lru_cache
def get_agent(user_id: str = "default") -> LifeCopilotAgent:
    return LifeCopilotAgent(user_id=user_id)
