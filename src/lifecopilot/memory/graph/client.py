"""Neo4j client wrapper with health check and connection management."""

from __future__ import annotations

import logging
from typing import Any

from neo4j import GraphDatabase

from lifecopilot.core.config import Settings
from lifecopilot.memory.graph.repository import CypherRepository

logger = logging.getLogger(__name__)


class Neo4jClient:
    """Neo4j 图谱客户端，持有连接并暴露仓库接口。"""

    def __init__(self, settings: Settings):
        self._uri = settings.neo4j_uri
        self._user = settings.neo4j_user
        self._password = settings.neo4j_password
        self._driver: Any = None
        self._repo: CypherRepository | None = None
        self._healthy = False
        self._init()

    def _init(self) -> None:
        try:
            self._driver = GraphDatabase.driver(
                self._uri,
                auth=(self._user, self._password),
                connection_timeout=5,
                max_connection_lifetime=30,
            )
            # 验证连接
            with self._driver.session() as session:
                session.run("RETURN 1")
            self._repo = CypherRepository(self._driver)
            self._healthy = True
            logger.info("Neo4j connected at %s", self._uri)
        except Exception as e:
            logger.warning("Neo4j connection failed: %s", e)
            self._driver = None
            self._repo = None
            self._healthy = False

    @property
    def healthy(self) -> bool:
        return self._healthy and self._driver is not None

    @property
    def repo(self) -> CypherRepository:
        if not self._repo:
            raise RuntimeError("Neo4j not available")
        return self._repo

    # ---- 委托 ----

    def save_fact(self, user_id: str, text: str, tags: list[str] | None = None, source: str = "chat") -> dict[str, Any]:
        return self.repo.save_fact(user_id, text, tags, source)

    def query_facts(self, user_id: str, query: str, limit: int = 5) -> list[dict[str, Any]]:
        return self.repo.query_facts(user_id, query, limit)

    def save_preference(self, user_id: str, key: str, value: str) -> dict[str, Any]:
        return self.repo.save_preference(user_id, key, value)

    def query_preferences(self, user_id: str, limit: int = 20) -> list[dict[str, Any]]:
        return self.repo.query_preferences(user_id, limit)

    def close(self) -> None:
        if self._driver:
            self._driver.close()
            self._healthy = False
