"""Server-Sent Events framing shared by query streaming and job progress (T15).

Frames follow D24 exactly: ``event: <name>\\ndata: <json>\\n\\n``. The browser
consumes them with ``fetch`` plus a stream reader because ``EventSource`` cannot
POST; a comment heartbeat keeps proxies from closing idle connections.
"""

from __future__ import annotations

import json
from collections.abc import Iterable, Iterator
from typing import Any

SSE_MEDIA_TYPE = "text/event-stream"
HEARTBEAT_SECONDS = 15.0


def frame(event: str, data: dict[str, Any] | Any) -> str:
    """Render one SSE frame."""
    payload = data if isinstance(data, str) else json.dumps(data, ensure_ascii=False)
    return f"event: {event}\ndata: {payload}\n\n"


def comment(text: str = "keep-alive") -> str:
    """Render one SSE comment line (used as a heartbeat)."""
    return f": {text}\n\n"


def frames(events: Iterable[tuple[str, dict[str, Any]]]) -> Iterator[str]:
    """Render an iterable of ``(event, data)`` pairs as SSE frames."""
    for event, data in events:
        yield frame(event, data)


__all__ = ["HEARTBEAT_SECONDS", "SSE_MEDIA_TYPE", "comment", "frame", "frames"]
