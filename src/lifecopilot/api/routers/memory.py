"""Memory routes: knowledge graph visualization."""

from fastapi import APIRouter

from lifecopilot.api.deps import ApiKeyDep
from lifecopilot.memory import get_memory_service

router = APIRouter(prefix="/memory", tags=["memory"])


@router.get("/graph")
async def memory_graph(_: ApiKeyDep, user_id: str = "default"):
    """返回用户记忆的知识图谱（节点 + 关系）。"""
    svc = get_memory_service(user_id)
    return svc.to_graph()
