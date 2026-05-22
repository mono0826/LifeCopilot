"""Web UI routes."""

from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, RedirectResponse

from lifecopilot.core.config import get_settings

page_router = APIRouter(tags=["ui"])
api_router = APIRouter(tags=["ui"])

_STATIC_DIR = Path(__file__).resolve().parent.parent / "static"


@page_router.get("/chat", include_in_schema=False)
async def chat_page():
    path = _STATIC_DIR / "chat.html"
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Chat UI not found")
    return FileResponse(path, media_type="text/html; charset=utf-8")


@api_router.get("/ui/bootstrap")
async def ui_bootstrap():
    """开发环境返回 API 前缀与 Key，便于页面自动填充。"""
    settings = get_settings()
    if not settings.is_development:
        raise HTTPException(status_code=404, detail="Not available")
    return {
        "api_prefix": settings.api_prefix,
        "api_key": settings.api_key,
    }
