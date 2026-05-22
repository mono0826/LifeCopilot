"""SSE stream event helpers."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncIterator
from typing import Any


def format_sse(event: dict[str, Any]) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


async def chunk_text(text: str, size: int = 8, delay: float = 0.0) -> AsyncIterator[str]:
    if not text:
        return
    for i in range(0, len(text), size):
        yield text[i : i + size]
        if delay > 0:
            await asyncio.sleep(delay)
