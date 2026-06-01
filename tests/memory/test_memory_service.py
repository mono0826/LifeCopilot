"""Tests for MemoryService local fallback (step 8).

Chroma 和 Neo4j 默认禁用，仅测试纯内存 fallback 路径，
确保后端不可用时系统仍正常工作。
"""

import os
import pytest
from lifecopilot.core.config import reload_settings
from lifecopilot.memory.service import MemoryService, clear_cache, MEMORY_DIR
from lifecopilot.memory import get_memory_service


@pytest.fixture(autouse=True)
def _disable_backends(monkeypatch, tmp_path):
    """所有测试禁用 Chroma 和 Neo4j，使用临时目录避免文件残留。"""
    monkeypatch.setenv("CHROMA_ENABLED", "false")
    monkeypatch.setenv("NEO4J_ENABLED", "false")
    # 用 tmp_path 覆盖 MEMORY_DIR
    import lifecopilot.memory.service as svc_mod
    svc_mod.MEMORY_DIR = tmp_path / "memory"
    reload_settings()
    clear_cache()
    yield
    clear_cache()


def test_memory_service_local_fallback():
    """即使 Chroma 和 Neo4j 都不可用，应仍能通过本地字典读写。"""
    svc = MemoryService(user_id="test_user")

    # 写入
    result = svc.save_memory("我喜欢古风音乐", tags=["music", "偏好"], source="chat")
    assert result["status"] == "ok"
    assert "local" in result["stores"]

    # 检索
    recall = svc.recall("古风")
    assert len(recall["local_hits"]) > 0
    assert "古风" in recall["local_hits"][0]["text"]


def test_save_preference():
    svc = MemoryService(user_id="test_user")

    result = svc.save_preference("喜欢的音乐", "古风")
    assert result["status"] == "ok"

    recall = svc.recall("喜欢的音乐")
    assert len(recall["local_hits"]) >= 1


def test_recall_without_data_returns_empty():
    svc = MemoryService(user_id="empty_user")

    recall = svc.recall("anything")
    assert isinstance(recall["vector_hits"], list)
    assert isinstance(recall["graph_hits"], list)
    assert isinstance(recall["local_hits"], list)
    assert len(recall["local_hits"]) == 0


def test_multiple_users_isolated():
    svc1 = MemoryService(user_id="user_a")
    svc2 = MemoryService(user_id="user_b")

    svc1.save_memory("user_a 的秘密", tags=["secret"])
    svc2.save_memory("user_b 的秘密", tags=["secret"])

    r1 = svc1.recall("秘密")
    r2 = svc2.recall("秘密")

    assert len(r1["local_hits"]) == 1
    assert len(r2["local_hits"]) == 1


def test_service_cache():
    svc1 = get_memory_service("cached_user")
    svc2 = get_memory_service("cached_user")
    assert svc1 is svc2  # 同一 user_id 应返回同一实例

    svc3 = get_memory_service("other_user")
    assert svc1 is not svc3  # 不同 user_id 应不同实例
