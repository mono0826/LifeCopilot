"""Unified memory service: Chroma (vector) + Neo4j (graph) + JSON file fallback.

Lazy initialization — 不连接后端不影响工具注册，首次读写时才真正连接。
JSON 文件保证本地持久化，重启不丢。
"""

from __future__ import annotations

import json
import logging
import os
import re
from pathlib import Path
from typing import Any

from lifecopilot.core.config import Settings, get_settings

logger = logging.getLogger(__name__)

MEMORY_DIR = Path(__file__).resolve().parents[3] / "data" / "memory"


class MemoryService:
    """双轨记忆门面；自动降级到 JSON 文件 + 内存字典当后端不可用。"""

    def __init__(self, user_id: str = "default"):
        self.user_id = user_id
        self._settings: Settings | None = None
        self._vector: Any = None
        self._graph: Any = None
        self._local: dict[str, Any] = {}  # 内存缓存（始终可用）
        self._vector_init_done = False
        self._graph_init_done = False
        self._global_path = MEMORY_DIR / f"{user_id}_global.json"
        self._temporal_path = MEMORY_DIR / f"{user_id}_temporal.json"
        self._save_count = 0
        self._summary: dict[str, Any] = {}
        self._summary_path = MEMORY_DIR / f"{user_id}_summary.json"
        self._load_summary()
        self._load_from_file()

    def _load_summary(self) -> None:
        """从独立文件加载总结归档。"""
        try:
            if self._summary_path.exists() and self._summary_path.stat().st_size > 0:
                with self._summary_path.open(encoding="utf-8") as f:
                    self._summary = json.load(f)
        except Exception as e:
            logger.warning("Failed to load summary file: %s", e)

    # ---- 文件持久化 ----

    def _load_from_file(self) -> None:
        """启动时只加载全局信息文件；时间敏感信息延迟到首次搜索时加载。"""
        try:
            if self._global_path.exists():
                with self._global_path.open(encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self._local.update(data)
                logger.info("Loaded global memory from %s", self._global_path)
        except Exception as e:
            logger.warning("Failed to load global memory file: %s", e)
        # 时间敏感文件按需加载
        self._temporal_loaded = False

    def _ensure_temporal_loaded(self) -> None:
        """懒加载时间敏感信息。"""
        if self._temporal_loaded:
            return
        self._temporal_loaded = True
        try:
            if self._temporal_path.exists():
                with self._temporal_path.open(encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, dict):
                    self._local.update(data)
                logger.info("Loaded temporal memory from %s", self._temporal_path)
        except Exception as e:
            logger.warning("Failed to load temporal memory file: %s", e)

    def _save_to_file(self) -> None:
        """按 keep_history 分别写入两个文件。"""
        try:
            MEMORY_DIR.mkdir(parents=True, exist_ok=True)
            global_data = {}
            temporal_data = {}
            for k, v in self._local.items():
                if v.get("_keep_history"):
                    temporal_data[k] = v
                else:
                    global_data[k] = v
            # 写全局文件（按 key 排序）
            sorted_global = dict(sorted(global_data.items(), key=lambda x: x[0]))
            tmp = self._global_path.with_suffix(".tmp")
            with tmp.open("w", encoding="utf-8") as f:
                json.dump(sorted_global, f, ensure_ascii=False, indent=2)
            tmp.replace(self._global_path)
            # 写时间敏感文件（按 created_at 排序）
            sorted_temporal = dict(sorted(temporal_data.items(), key=lambda x: x[1].get("created_at", "")))
            tmp = self._temporal_path.with_suffix(".tmp")
            with tmp.open("w", encoding="utf-8") as f:
                json.dump(sorted_temporal, f, ensure_ascii=False, indent=2)
            tmp.replace(self._temporal_path)
        except Exception as e:
            logger.warning("Failed to save memory files: %s", e)

    # ---- 延迟初始化 ----

    def _init_vector(self) -> None:
        if self._vector_init_done:
            return
        self._vector_init_done = True
        settings = self._get_settings()
        if not settings.chroma_enabled:
            logger.info("Chroma disabled by config")
            return
        try:
            from lifecopilot.memory.vector.client import ChromaClient

            self._vector = ChromaClient(settings, self.user_id)
            if self._vector.healthy:
                logger.info("Chroma vector store ready (lazy)")
            else:
                logger.warning("Chroma health check failed, not available")
                self._vector = None
        except Exception as e:
            logger.warning("Chroma init failed, falling back: %s", e)
            self._vector = None

    def _init_graph(self) -> None:
        if self._graph_init_done:
            return
        self._graph_init_done = True
        settings = self._get_settings()
        if not settings.neo4j_enabled:
            logger.info("Neo4j disabled by config")
            return
        try:
            from lifecopilot.memory.graph.client import Neo4jClient

            self._graph = Neo4jClient(settings)
            if self._graph.healthy:
                logger.info("Neo4j graph store ready (lazy)")
            else:
                logger.warning("Neo4j health check failed, not available")
                self._graph = None
        except Exception as e:
            logger.warning("Neo4j init failed, falling back: %s", e)
            self._graph = None

    def _get_settings(self) -> Settings:
        if self._settings is None:
            self._settings = get_settings()
        return self._settings

    @property
    def vector_ready(self) -> bool:
        self._init_vector()
        return self._vector is not None and getattr(self._vector, "healthy", False)

    @property
    def graph_ready(self) -> bool:
        self._init_graph()
        return self._graph is not None and getattr(self._graph, "healthy", False)

    # ---- 写入 ----

    def save_memory(
        self,
        text: str,
        tags: list[str] | None = None,
        source: str = "chat",
        keep_history: bool = False,
        key: str = "",
    ) -> dict[str, Any]:
        tags = tags or []
        result: dict[str, Any] = {"status": "ok", "stores": []}

       
        if self.vector_ready:
            try:
                self._vector.upsert(text, tags=tags, source=source)
                result["stores"].append("vector")
            except Exception as e:
                logger.error("Vector save failed: %s", e)

        if self.graph_ready:
            try:
                self._graph.save_fact(self.user_id, text, tags=tags, source=source)
                result["stores"].append("graph")
            except Exception as e:
                logger.error("Graph save failed: %s", e)

        # 生成条目
        from datetime import datetime, timezone
        now = datetime.now(timezone.utc).isoformat(timespec="minutes")
        entry = {"text": text, "tags": tags, "source": source, "created_at": now, "_keep_history": keep_history}

        print(f"entry = {entry}\n")  # --- IGNORE ---

        category = tags[0] if tags else ""

        # 查找要更新的目标：按 key 匹配，未命中时按分类匹配（update 或 keep_history）
        target_key = None
        if key:
            for k in reversed(list(self._local.keys())):
                if self._local[k].get("_key") == key and self._local[k].get("_keep_history") == True:
                    target_key = k
                    break
        if not target_key and category:
            for k in reversed(list(self._local.keys())):
                if category in (self._local[k].get("tags") or []):
                    if source in ("llm_update", "update") or self._local[k].get("_keep_history"):
                        target_key = k

        # 新 key 沿用文件格式 {user_id}:{num}，取最大 num+1 避免冲突
        max_num = -1
        for k in self._local:
            parts = k.rsplit(":", 1)
            if len(parts) == 2 and parts[0] == self.user_id and parts[1].isdigit():
                max_num = max(max_num, int(parts[1]))
        new_key = f"{self.user_id}:{max_num + 1}"
        local_key = target_key if target_key else new_key
        entry["_key"] = key or ""
        print(f"local = {self._local}\n")  # --- IGNORE ---

        self._local[local_key] = entry
        print(f"local = {self._local}\n")  # --- IGNORE ---

        if target_key:
            logger.info("Updated memory [%s]: %s", category, text[:60])
        else:
            logger.info("Saved memory [%s]: %s", category, text[:60])

        if keep_history:
            # keep_history 的 save 不覆盖已有记录
            pass  # 上面已处理

        self._save_count += 1
        self._save_to_file()
        result["stores"].append("local")
        result["local_count"] = len(self._local)
        return result


    def save_preference(self, key: str, value: str) -> dict[str, Any]:
        text = f"偏好: {key} = {value}"
        return self.save_memory(text, tags=["preference"], source="user")

    # ---- 检索 ----

    def recall(self, query: str, top_k: int = 5) -> dict[str, Any]:
        self._ensure_temporal_loaded()
        result: dict[str, Any] = {
            "user_id": self.user_id,
            "query": query,
            "vector_hits": [],
            "graph_hits": [],
            "local_hits": [],
            "stores_used": [],
        }

        if self.vector_ready:
            try:
                hits = self._vector.search(query, top_k=top_k)
                result["vector_hits"] = hits
                result["stores_used"].append("vector")
            except Exception as e:
                logger.error("Vector search failed: %s", e)

        if self.graph_ready:
            try:
                hits = self._graph.query_facts(self.user_id, query, limit=top_k)
                result["graph_hits"] = hits
                result["stores_used"].append("graph")
            except Exception as e:
                logger.error("Graph query failed: %s", e)

        # 本地 + 文件：关键词匹配
        local_hits = self._search_local(query, top_k)
        if local_hits:
            result["local_hits"] = local_hits
            result["stores_used"].append("local")

        return result

    def _all_local(self) -> dict[str, Any]:
        """返回所有本地记忆（含时间敏感）。"""
        self._ensure_temporal_loaded()
        return {k: {"id": k, "text": v["text"], "tags": v["tags"], "key": v.get("_key", "")} for k, v in self._local.items() if not k.startswith("__")}

    def _search_local(self, query: str, top_k: int) -> list[dict[str, Any]]:
        if not query or not query.strip():
            return list(self._all_local().values())[:top_k]
        hits = []
        keywords = [w.strip() for w in re.split(r"[\s,，、]+", query.lower()) if len(w.strip()) > 1]
        for k, v in self._local.items():
            text_lower = v["text"].lower()
            entry_key = v.get("_key", "").lower()
            score = 0.0
            for kw in keywords:
                if kw in text_lower or kw in entry_key:
                    score += 1.0
                elif any(char in text_lower for char in kw):
                    score += 0.3
            if score > 0:
                entry_key = v.get("_key", "")
                hits.append({"id": k, "text": v["text"], "tags": v["tags"], "key": entry_key, "score": round(score, 2)})
        hits.sort(key=lambda x: x["score"], reverse=True)
        return hits[:top_k]


    # ---- 全局信息（与会话无关的静态信息） ----

    def get_global(self) -> dict[str, str]:
        """返回全局静态信息，key→内容（带 _key 后缀区分同名分类）。"""
        result: dict[str, str] = {}
        for v in self._local.values():
            if v.get("_keep_history") or v.get("_key", "").endswith("_mood"):
                continue
            text = v.get("text", "")
            entry_key = v.get("_key", "")
            m = re.match(r"([^：]+)：(.*)", text)
            if m:
                cat = m.group(1).strip()
                val = m.group(2).strip()
                label = f"{cat}({entry_key})" if entry_key else cat
                result[label] = val
        return result

    # ---- 总结归档 ----

    def needs_summary(self) -> bool:
        """每 5 次保存后触发一次总结。"""
        return self._save_count > 0 and self._save_count % 5 == 0

    def get_summary(self) -> dict[str, Any]:
        return self._summary

    def set_summary(self, summary: dict[str, Any]) -> None:
        self._summary = summary
        import json
        path = MEMORY_DIR / f"{self.user_id}_summary.json"
        MEMORY_DIR.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        with tmp.open("w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        tmp.replace(path)

    # ---- 知识图谱导出 ----

    def to_graph(self) -> dict[str, Any]:
        """将记忆转换为知识图谱结构（节点 + 关系），供前端可视化。"""
        nodes: list[dict[str, Any]] = []
        edges: list[dict[str, Any]] = []

        # 用户节点：优先用 key=user_name，其次用姓名标签，没有则用 user_id
        user_label = self.user_id
        for k, v in self._local.items():
            if v.get("_key") == "user_name":
                m2 = re.search(r"：(.*)", v.get("text", ""))
                if m2:
                    user_label = m2.group(1).strip()
                    break
        if user_label == self.user_id:
            for k, v in self._local.items():
                if "姓名" in (v.get("tags") or []):
                    m2 = re.search(r"：(.*)", v.get("text", ""))
                    if m2:
                        user_label = m2.group(1).strip()
                        break
        nodes.append({"id": "user", "label": user_label, "type": "User", "size": 28})

        # 分类枢纽节点（来自总结归档）
        category_icons = {
            "profile": "📋", "preferences": "❤️", "emotions": "😊",
            "work": "💼", "health": "🏥", "habits": "🔄", "other": "📌",
        }
        summary = self.get_summary()
        summary_categories = set()
        if summary:
            for cat_key, cat_label in [("emotions", "情绪"), ("preferences", "偏好"),
                                        ("work", "工作"), ("health", "健康"),
                                        ("habits", "习惯"), ("other", "其他")]:
                items = summary.get(cat_key, [])
                if items:
                    hub_id = f"hub_{cat_key}"
                    icon = category_icons.get(cat_key, "📌")
                    nodes.append({
                        "id": hub_id, "label": f"{icon} {cat_label}",
                        "type": "Category", "size": 22, "opacity": 0.9,
                    })
                    edges.append({
                        "source": "user", "target": hub_id,
                        "relation": f"has_{cat_key}", "time": "",
                    })
                    summary_categories.add(cat_key)

        # 原始条目节点（跳过 __ 开头的内部条目）
        seen_categories: set[str] = set()
        for k, v in self._local.items():
            if k.startswith("__"):
                continue
            text = v.get("text", "")
            tags = v.get("tags", [])
            created_at = v.get("created_at", "")
            cat = tags[0] if tags else "其他"

            m = re.match(r"[^：]+：(.*)", text)
            content = m.group(1).strip() if m else text

            node_id = f"{cat}_{len(nodes)}"
            is_history = v.get("source", "").endswith("_update") and cat in seen_categories

            nodes.append({
                "id": node_id,
                "label": content[:30],
                "type": cat,
                "time": created_at,
                "size": 18 if not is_history else 14,
                "opacity": 1.0 if not is_history else 0.6,
            })

            # 先连到分类枢纽，没有枢纽再连用户
            target_hub = None
            for ck, cl in [("emotions", "情绪"), ("preferences", "偏好"),
                           ("work", "工作"), ("health", "健康"),
                           ("habits", "习惯")]:
                if cat == cl and ck in summary_categories:
                    target_hub = f"hub_{ck}"
                    break
            edges.append({
                "source": target_hub or "user",
                "target": node_id,
                "relation": f"has_{cat}",
                "time": created_at,
            })
            seen_categories.add(cat)

        return {"nodes": nodes, "edges": edges}


# 模块级缓存
_service_cache: dict[str, MemoryService] = {}


def get_memory_service(user_id: str = "default") -> MemoryService:
    if user_id not in _service_cache:
        _service_cache[user_id] = MemoryService(user_id)
    return _service_cache[user_id]


def clear_cache() -> None:
    _service_cache.clear()
