"""Knowledge ingestion pipeline for Neo4j (for batch import scripts)."""

from __future__ import annotations

from lifecopilot.memory.graph.client import Neo4jClient


def ingest_facts(client: Neo4jClient, user_id: str, facts: list[dict[str, str]]) -> list[dict]:
    """批量导入结构化事实。

    facts: [{"text": "...", "tags": [...], "source": "..."}, ...]
    """
    results = []
    for fact in facts:
        result = client.save_fact(
            user_id=user_id,
            text=fact["text"],
            tags=fact.get("tags"),
            source=fact.get("source", "batch"),
        )
        results.append(result)
    return results
