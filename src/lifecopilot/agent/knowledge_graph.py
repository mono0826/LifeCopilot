"""Knowledge graph sub-agent: manages graph structure using LLM reasoning."""

from __future__ import annotations

import json
import logging
import re
from typing import Any

from langchain_core.messages import HumanMessage

from lifecopilot.memory import get_memory_service

logger = logging.getLogger(__name__)

GRAPH_FILE = "graph_structure.json"


def _load_graph(user_id: str) -> dict[str, Any]:
    from lifecopilot.memory.service import MEMORY_DIR
    path = MEMORY_DIR / f"{user_id}_{GRAPH_FILE}"
    if path.exists() and path.stat().st_size > 0:
        try:
            with path.open(encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, ValueError):
            logger.warning("Corrupted graph file, resetting: %s", path)
            path.unlink(missing_ok=True)
    return {"nodes": [], "edges": []}


def _clean_graph(graph: dict[str, Any]) -> dict[str, Any]:
    """后处理：去除冗余的名字节点（名字已作为 user 的 label）。"""
    user_node = next((n for n in graph.get("nodes", []) if n.get("id") == "user"), None)
    if not user_node:
        return graph
    user_name = user_node.get("label", "")
    if not user_name or user_name == "default":
        return graph

    keep_ids = {"user"}
    for n in graph.get("nodes", []):
        if n.get("type") in ("姓名", "name") and n.get("label") == user_name:
            continue  # 跳过与 user label 相同的名字节点
        keep_ids.add(n.get("id", ""))

    graph["nodes"] = [n for n in graph["nodes"] if n.get("id") in keep_ids]
    graph["edges"] = [e for e in graph.get("edges", [])
                      if e.get("source") in keep_ids and e.get("target") in keep_ids]
    return graph


def _save_graph(user_id: str, graph: dict[str, Any]) -> None:
    from lifecopilot.memory.service import MEMORY_DIR
    MEMORY_DIR.mkdir(parents=True, exist_ok=True)
    path = MEMORY_DIR / f"{user_id}_{GRAPH_FILE}"
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(graph, f, ensure_ascii=False, indent=2)
    tmp.replace(path)


def _load_all_memory(user_id: str) -> list[dict[str, str]]:
    """从 global 和 temporal 文件加载所有记忆条目。"""
    svc = get_memory_service(user_id)
    items = []
    for v in (svc._all_local() or {}).values():
        text = v.get("text", "")
        m = re.match(r"([^：]+)：(.*)", text)
        if m:
            items.append({
                "category": m.group(1).strip(),
                "content": m.group(2).strip(),
                "tags": v.get("tags", []),
                "key": v.get("key", ""),
                "keep_history": v.get("_keep_history", False),
            })
    return items


def _build_initial_graph(user_id: str) -> dict[str, Any]:
    """代码阶段：从记忆条目构建初始图谱（不含子 agent）。"""
    items = _load_all_memory(user_id)
    nodes = []
    edges = []

    # 用户节点
    user_label = "default"
    for item in items:
        if item.get("key") == "user_name":
            user_label = item["content"]
            break
    nodes.append({"id": "user", "label": user_label, "type": "user"})

    # 按 category 分组
    groups: dict[str, list] = {}
    for item in items:
        cat = item["category"]
        if cat not in groups:
            groups[cat] = []
        groups[cat].append(item)

    # 排除已用作 user label 的姓名
    exclude_name_type = "姓名"

    for cat, cat_items in groups.items():
        if cat == exclude_name_type:
            remain = [i for i in cat_items if i.get("key") != "user_name"]
            if not remain:
                continue
            cat_items = remain

        if len(cat_items) == 1:
            nid = f"{cat}_1"
            nodes.append({"id": nid, "label": cat_items[0]["content"], "type": cat})
            edges.append({"source": "user", "target": nid, "relation": cat})
        else:
            hub_id = f"{cat}_hub"
            nodes.append({"id": hub_id, "label": cat, "type": "hub"})
            edges.append({"source": "user", "target": hub_id, "relation": cat})
            for idx, item in enumerate(cat_items, 1):
                nid = f"{cat}_{idx}"
                nodes.append({"id": nid, "label": item["content"], "type": cat})
                edges.append({"source": nid, "target": hub_id, "relation": "属于"})

    return {"nodes": nodes, "edges": edges}


def _llm_refine_graph(llm: Any, user_id: str, initial: dict[str, Any]) -> dict[str, Any]:
    """LLM 阶段：子 agent 对初始图谱进行整理去重。"""
    initial_str = json.dumps(initial, ensure_ascii=False)

    prompt = f"""你是一个知识图谱整理助手。初始图谱结构如下：

{initial_str}

请检查并优化：
1. 合并同 type 下内容过于相近的节点（如"心情不好"和"心情低落"）
2. 修正明显不合理的分类
3. 确保用户节点 label 正确

输出优化后的完整图谱。格式：
{{"nodes": [{{"id", "label", "type"}}], "edges": [{{"source", "target", "relation"}}]}}"""

    try:
        resp = llm.invoke([HumanMessage(content=prompt)])
        raw = resp.content if hasattr(resp, "content") else str(resp)
        brace_start = raw.find("{")
        if brace_start >= 0:
            depth = 0
            for i in range(brace_start, len(raw)):
                if raw[i] == "{": depth += 1
                elif raw[i] == "}": depth -= 1
                if depth == 0:
                    data = json.loads(raw[brace_start:i+1])
                    if "nodes" in data and "edges" in data:
                        return data
    except Exception as e:
        logger.warning("Graph LLM refine failed: %s", e)

    return initial


def rebuild_graph(llm: Any, user_id: str) -> dict[str, Any]:
    """全量重建：代码构建图谱，速度快。"""
    result = _build_initial_graph(user_id)
    result = _clean_graph(result)
    _save_graph(user_id, result)
    return result


def update_graph(llm: Any, user_id: str, new_memory: list[dict[str, str]]) -> dict[str, Any]:
    """增量更新：代码合并新记忆到图谱。"""
    # 每次都从记忆文件重新构建（轻量，毫秒级）
    return rebuild_graph(llm, user_id)

    # 追加新节点
    counter = len(existing["nodes"])
    for item in new_memory:
        counter += 1
        nid = f"{item['category']}_{counter}"
        existing["nodes"].append({
            "id": nid, "label": item["content"], "type": item["category"]
        })
        existing["edges"].append({
            "source": "user", "target": nid, "relation": item["category"]
        })

    _save_graph(user_id, existing)
    return existing


def get_graph(user_id: str) -> dict[str, Any]:
    return _load_graph(user_id)
