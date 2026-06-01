"""Neo4j Cypher operations for memory CRUD."""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from typing import Any

from neo4j import AsyncGraphDatabase, GraphDatabase

from lifecopilot.memory.graph.schema import (
    N_FACT,
    N_PREFERENCE,
    N_TAG,
    N_USER,
    R_HAS_FACT,
    R_HAS_PREFERENCE,
    R_TAGGED,
)

logger = logging.getLogger(__name__)


class CypherRepository:
    """封装 Neo4j 读写操作的仓库。"""

    def __init__(self, driver: Any):
        self._driver = driver

    # ---- 写入 ----

    def ensure_user(self, user_id: str) -> None:
        """确保用户节点存在。"""
        with self._driver.session() as session:
            session.run(
                f"MERGE (u:{N_USER} {{id: $id}}) RETURN u",
                id=user_id,
            )

    def save_fact(
        self,
        user_id: str,
        text: str,
        tags: list[str] | None = None,
        source: str = "chat",
    ) -> dict[str, Any]:
        """保存一条事实到用户下。"""
        self.ensure_user(user_id)
        ts = datetime.now(timezone.utc).isoformat()

        with self._driver.session() as session:
            result = session.run(
                f"""
                MATCH (u:{N_USER} {{id: $user_id}})
                CREATE (f:{N_FACT} {{text: $text, created_at: $ts, source: $source}})
                CREATE (u)-[:{R_HAS_FACT}]->(f)
                RETURN elementId(f) AS id
                """,
                user_id=user_id,
                text=text,
                ts=ts,
                source=source,
            )
            record = result.single()
            fact_id = record["id"] if record else None

            # 打标签
            if tags and fact_id:
                for tag in tags:
                    session.run(
                        f"""
                        MATCH (f:{N_FACT}) WHERE elementId(f) = $fact_id
                        MERGE (t:{N_TAG} {{name: $tag}})
                        CREATE (f)-[:{R_TAGGED}]->(t)
                        """,
                        fact_id=fact_id,
                        tag=tag,
                    )

            return {"id": fact_id, "text": text, "source": source, "tags": tags or []}

    def save_preference(self, user_id: str, key: str, value: str) -> dict[str, Any]:
        """保存用户偏好。"""
        self.ensure_user(user_id)
        text = f"{key}: {value}"

        with self._driver.session() as session:
            result = session.run(
                f"""
                MATCH (u:{N_USER} {{id: $user_id}})
                MERGE (p:{N_PREFERENCE} {{key: $key}})
                SET p.value = $value, p.updated_at = $ts
                MERGE (u)-[:{R_HAS_PREFERENCE}]->(p)
                RETURN elementId(p) AS id, p.value AS val
                """,
                user_id=user_id,
                key=key,
                value=value,
                ts=datetime.now(timezone.utc).isoformat(),
            )
            record = result.single()
            return {"id": record["id"] if record else None, "key": key, "value": value}

    # ---- 检索 ----

    def query_facts(self, user_id: str, query: str, limit: int = 5) -> list[dict[str, Any]]:
        """关键词搜索用户事实。"""
        with self._driver.session() as session:
            result = session.run(
                f"""
                MATCH (u:{N_USER} {{id: $user_id}})-[:{R_HAS_FACT}]->(f:{N_FACT})
                WHERE f.text CONTAINS $keyword
                OPTIONAL MATCH (f)-[:{R_TAGGED}]->(t:{N_TAG})
                RETURN f.text AS text, f.source AS source, f.created_at AS created_at,
                       collect(DISTINCT t.name) AS tags
                LIMIT $limit
                """,
                user_id=user_id,
                keyword=query,
                limit=limit,
            )
            return [
                {
                    "text": record["text"],
                    "source": record["source"],
                    "created_at": record.get("created_at", ""),
                    "tags": record.get("tags", []),
                    "score": 0.6,
                }
                for record in result
            ]

    def query_preferences(self, user_id: str, limit: int = 20) -> list[dict[str, Any]]:
        """获取用户的所有偏好。"""
        with self._driver.session() as session:
            result = session.run(
                f"""
                MATCH (u:{N_USER} {{id: $user_id}})-[:{R_HAS_PREFERENCE}]->(p:{N_PREFERENCE})
                RETURN p.key AS key, p.value AS value
                LIMIT $limit
                """,
                user_id=user_id,
                limit=limit,
            )
            return [{"key": record["key"], "value": record["value"]} for record in result]
