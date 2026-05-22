"""API Key authentication."""

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

from lifecopilot.core.config import get_settings

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


async def verify_api_key(api_key: str | None = Security(api_key_header)) -> str:
    settings = get_settings()
    expected = settings.api_key
    if not expected:
        return "anonymous"
    if not api_key or api_key != expected:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing API key",
        )
    return api_key
