"""HTTP helpers for the MCP transport tests (T14)."""

from __future__ import annotations

import threading
import time
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager

import httpx2
import uvicorn
from mcp.client.streamable_http import streamable_http_client
from starlette.applications import Starlette
from starlette.types import ASGIApp

from clinic_rag.adapters.mcp.mount import McpMount


@contextmanager
def serve_app(app: ASGIApp) -> Iterator[int]:
    """Run an ASGI app on an ephemeral loopback port and yield the port."""
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=0,
        log_level="warning",
        lifespan="on",
    )
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    deadline = time.monotonic() + 20
    while not server.started:
        if time.monotonic() > deadline:  # pragma: no cover - startup failure
            raise RuntimeError("uvicorn did not start in time")
        time.sleep(0.02)
    sockets = server.servers[0].sockets
    port = sockets[0].getsockname()[1]
    try:
        yield port
    finally:
        server.should_exit = True
        thread.join(timeout=10)


@asynccontextmanager
async def authed_transport(url: str, token: str | None) -> AsyncIterator[tuple]:
    """Streamable-HTTP transport that adds a bearer token to every request."""
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    async with (
        httpx2.AsyncClient(headers=headers) as http_client,
        streamable_http_client(url, http_client=http_client) as streams,
    ):
        yield streams


def mount_host(mount: McpMount) -> Starlette:
    """A Starlette host that enters the mount lifespan and mounts both apps."""

    @asynccontextmanager
    async def lifespan(_app: Starlette) -> AsyncIterator[None]:
        async with mount.lifespan():
            yield

    host = Starlette(lifespan=lifespan)
    for prefix, app in mount.apps.items():
        host.mount(prefix, app)
    return host


def mount_host_without_lifespan(mount: McpMount) -> Starlette:
    """A deliberately broken host that never enters the session managers."""
    host = Starlette()
    for prefix, app in mount.apps.items():
        host.mount(prefix, app)
    return host
