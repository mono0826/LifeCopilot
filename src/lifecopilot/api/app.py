"""FastAPI application factory."""

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles

from lifecopilot import __version__
from lifecopilot.api.routers import chat, health, llm, memory, session, ui
from lifecopilot.core.config import get_settings


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title=f"{settings.app_name} API",
        version=__version__,
        description="LifeCopilot 生活助手 API",
    )

    prefix = settings.api_prefix
    static_dir = Path(__file__).resolve().parent / "static"
    app.mount("/static", StaticFiles(directory=static_dir), name="static")

    app.include_router(ui.page_router)
    app.include_router(ui.api_router, prefix=prefix)
    app.include_router(health.router, prefix=prefix)
    app.include_router(llm.router, prefix=prefix)
    app.include_router(chat.router, prefix=prefix)
    app.include_router(memory.router, prefix=prefix)
    app.include_router(session.router, prefix=prefix)

    @app.get("/", include_in_schema=False)
    async def root():
        return RedirectResponse(url="/chat", status_code=302)

    return app


app = create_app()
