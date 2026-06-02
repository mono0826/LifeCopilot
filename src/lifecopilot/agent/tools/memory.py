"""Memory recall & save tools backed by MemoryService (Chroma + Neo4j)."""

from __future__ import annotations

import json

from langchain_core.tools import BaseTool, tool

from lifecopilot.memory import get_memory_service


def make_memory_recall_tool(user_id: str = "default") -> BaseTool:
    svc = get_memory_service(user_id)

    @tool
    def memory_recall(query: str) -> str:
        """检索用户偏好、历史事实与对话记忆。支持语义搜索。"""
        result = svc.recall(query, top_k=5)

        if result.get("vector_hits") or result.get("graph_hits") or result.get("local_hits"):
            # 有真实结果
            hits = result["vector_hits"] + result["graph_hits"] + result["local_hits"]
            hits.sort(key=lambda x: x.get("score", 0), reverse=True)
            lines = [f"找到 {len(hits)} 条相关记忆："]
            for i, h in enumerate(hits[:5], 1):
                text = h.get("text", "")
                tags = h.get("tags", [])
                key = h.get("key", "")
                tag_str = f" [{', '.join(tags)}]" if tags else ""
                key_str = f" (标识:{key})" if key else ""
                lines.append(f"{i}. {text[:300]}{tag_str}{key_str}")
            return json.dumps({"kind": "success", "hits": lines}, ensure_ascii=False)
        else:
            return json.dumps(
                {
                    "kind": "success",
                    "hits": [],
                    "note": "未找到相关记忆",
                    "stores": result.get("stores_used", []),
                },
                ensure_ascii=False,
            )

    return memory_recall


def make_memory_save_tool(user_id: str = "default") -> BaseTool:
    svc = get_memory_service(user_id)

    @tool
    def memory_save(text: str, tags: str = "") -> str:
        """保存一条用户记忆（偏好、事实等）。tags 为逗号分隔的标签。"""
        tag_list = [t.strip() for t in tags.split(",") if t.strip()]
        result = svc.save_memory(text, tags=tag_list, source="agent")
        return json.dumps(result, ensure_ascii=False)

    return memory_save
