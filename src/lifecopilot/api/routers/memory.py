"""Memory routes: knowledge graph visualization."""

from fastapi import APIRouter

from lifecopilot.api.deps import ApiKeyDep
from lifecopilot.agent.knowledge_graph import get_graph, rebuild_graph
from lifecopilot.llm.factory import create_chat_model

router = APIRouter(prefix="/memory", tags=["memory"])


@router.get("/graph")
async def memory_graph(_: ApiKeyDep, user_id: str = "default"):
    """返回子 Agent 管理的知识图谱。"""
    return get_graph(user_id)


@router.post("/graph/rebuild")
async def memory_graph_rebuild(_: ApiKeyDep, user_id: str = "default"):
    """从所有记忆重建知识图谱。"""
    llm = create_chat_model()
    result = rebuild_graph(llm, user_id)
    return {"status": "ok", "nodes": len(result.get("nodes", []))}
