"""Mountable, API-key-protected MCP endpoints for ``clinic-rag serve`` (S45, T14).

Two role-bound MCP servers are exposed: ``/mcp/patient`` and ``/mcp/operator``.
The API-key verifier is injected (the real implementation arrives with the REST
auth task), so this module stays independent from the future auth storage. The
host application must enter :attr:`McpMount.lifespan` in its own lifespan: a
mounted Starlette app never runs its own lifespan, and without it the first
request fails with the SDK's "Task group is not initialized" error.
"""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Callable
from contextlib import AbstractAsyncContextManager, AsyncExitStack, asynccontextmanager
from dataclasses import dataclass
from typing import Protocol

from mcp.server import MCPServer
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from clinic_rag.adapters.mcp.server import build_mcp_server
from clinic_rag.application.facade import ClinicRag
from clinic_rag.domain.models import Role

PATIENT_PATH = "/mcp/patient"
OPERATOR_PATH = "/mcp/operator"


class ApiKeyVerifier(Protocol):
    """Resolve a bearer token to its fixed retrieval role."""

    def verify(self, bearer: str) -> Role | None:
        """Return the role bound to the key, or ``None`` when it is invalid."""
        ...


@dataclass(frozen=True)
class McpMount:
    """The two role-bound MCP apps plus the lifespan the host must enter."""

    apps: dict[str, ASGIApp]
    lifespan: Callable[[], AbstractAsyncContextManager[None]]


def _bearer_token(scope: Scope) -> str | None:
    headers: list[tuple[bytes, bytes]] = scope.get("headers", [])
    for name, value in headers:
        if name.lower() == b"authorization":
            scheme, _, token = value.decode("latin-1").partition(" ")
            if scheme.lower() == "bearer" and token.strip():
                return token.strip()
    return None


async def _send_json(send: Send, status: int, payload: dict[str, object]) -> None:
    body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    message: Message = {
        "type": "http.response.start",
        "status": status,
        "headers": [
            (b"content-type", b"application/json; charset=utf-8"),
            (b"content-length", str(len(body)).encode("ascii")),
        ],
    }
    await send(message)
    await send({"type": "http.response.body", "body": body})


class _BearerGuard:
    """Authenticate ``Authorization: Bearer`` and enforce the mount's role."""

    def __init__(
        self,
        app: ASGIApp,
        *,
        verifier: ApiKeyVerifier,
        allowed_roles: frozenset[Role],
        mount: str,
    ) -> None:
        self._app = app
        self._verifier = verifier
        self._allowed_roles = allowed_roles
        self._mount = mount

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in {"http", "websocket"}:
            await self._app(scope, receive, send)
            return
        token = _bearer_token(scope)
        if token is None:
            await _send_json(
                send,
                401,
                {"error": {"code": "unauthorized", "message": "Falta la clave de API."}},
            )
            return
        try:
            role = self._verifier.verify(token)
        except Exception:
            role = None
        if role is None:
            await _send_json(
                send,
                401,
                {"error": {"code": "unauthorized", "message": "Clave de API inválida."}},
            )
            return
        if role not in self._allowed_roles:
            await _send_json(
                send,
                403,
                {
                    "error": {
                        "code": "forbidden",
                        "message": f"Esta clave no puede acceder a {self._mount}.",
                    }
                },
            )
            return
        await self._app(scope, receive, send)


class _SlashNormalizer:
    """Rewrite the exact mount path (empty remainder) to ``/`` for the SDK app."""

    def __init__(self, app: ASGIApp) -> None:
        self._app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] in {"http", "websocket"} and scope.get("path") in {"", "/"}:
            scope = {**scope, "path": "/"}
        await self._app(scope, receive, send)


def build_mcp_mount(rag: ClinicRag, verifier: ApiKeyVerifier) -> McpMount:
    """Build ``/mcp/patient`` and ``/mcp/operator`` apps with their lifespan."""
    patient = _role_server(rag, Role.PATIENT)
    operator = _role_server(rag, Role.OPERATOR)
    apps: dict[str, ASGIApp] = {
        PATIENT_PATH: _guard(
            patient,
            verifier=verifier,
            allowed_roles=frozenset({Role.PATIENT, Role.OPERATOR}),
            mount=PATIENT_PATH,
        ),
        OPERATOR_PATH: _guard(
            operator,
            verifier=verifier,
            allowed_roles=frozenset({Role.OPERATOR}),
            mount=OPERATOR_PATH,
        ),
    }

    @asynccontextmanager
    async def lifespan() -> AsyncIterator[None]:
        async with AsyncExitStack() as stack:
            for server in (patient, operator):
                await stack.enter_async_context(server.session_manager.run())
            yield

    return McpMount(apps=apps, lifespan=lifespan)


def _role_server(rag: ClinicRag, role: Role) -> MCPServer:
    return build_mcp_server(rag, role=role)


def _guard(
    server: MCPServer,
    *,
    verifier: ApiKeyVerifier,
    allowed_roles: frozenset[Role],
    mount: str,
) -> ASGIApp:
    starlette_app = server.streamable_http_app(streamable_http_path="/")
    return _BearerGuard(
        _SlashNormalizer(starlette_app),
        verifier=verifier,
        allowed_roles=allowed_roles,
        mount=mount,
    )


__all__ = [
    "OPERATOR_PATH",
    "PATIENT_PATH",
    "ApiKeyVerifier",
    "McpMount",
    "build_mcp_mount",
]
