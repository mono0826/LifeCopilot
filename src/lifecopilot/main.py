"""Application entry point."""

import uvicorn

from lifecopilot.api.app import app, create_app
from lifecopilot.core.config import get_settings


def run() -> None:
    settings = get_settings()
    uvicorn.run(
        "lifecopilot.main:app",
        host=settings.host,
        port=settings.port,
        reload=settings.debug and settings.is_development,
    )


if __name__ == "__main__":
    run()
