from fastapi import APIRouter

from lifecopilot import __version__
from lifecopilot.api.schemas.health import HealthResponse
from lifecopilot.core.config import get_settings

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthResponse)
async def health_check() -> HealthResponse:
    settings = get_settings()
    return HealthResponse(
        status="ok",
        app=settings.app_name,
        env=settings.env,
        version=__version__,
    )
