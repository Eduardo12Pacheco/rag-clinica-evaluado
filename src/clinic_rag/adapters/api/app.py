"""FastAPI application factory for ``clinic-rag serve`` (S44, S69, T15).

One process serves the versioned REST API, the SSE streams, the two role-bound
MCP mounts and the built React SPA. The factory takes an optional pre-built
container so tests can inject a temp-home composition root; production builds it
from settings. The lifespan enters the MCP session managers (a mounted app never
runs its own lifespan) and closes owned resources on shutdown.
"""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import Depends, FastAPI, Request
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from mcp.server.transport_security import TransportSecuritySettings
from starlette.middleware.base import BaseHTTPMiddleware

from clinic_rag import __version__
from clinic_rag.adapters.api.deps import AppServices, csrf_dependency
from clinic_rag.adapters.api.jobs import JobManager
from clinic_rag.adapters.api.routes import (
    apikeys,
    audit,
    auth,
    documents,
    evaluation,
    experiments,
    graph,
    health,
    jobs,
    mcp_snippets,
    query,
    traces,
)
from clinic_rag.adapters.api.routes import (
    settings as settings_routes,
)
from clinic_rag.adapters.api.security import SecurityHeadersMiddleware, install_error_handlers
from clinic_rag.adapters.mcp.mount import (
    OPERATOR_PATH,
    PATIENT_PATH,
    RepositoryApiKeyVerifier,
    build_mcp_mount,
)
from clinic_rag.application.facade import ClinicRag
from clinic_rag.bootstrap import Container, build_container
from clinic_rag.config import Settings

API_PREFIX = "/api/v1"
UI_MISSING_MESSAGE = "La interfaz web no está compilada. Ejecute `clinic-rag ui build`."


class McpSlashMiddleware(BaseHTTPMiddleware):
    """Rewrite the exact mount paths so ``/mcp/patient`` works without a redirect."""

    async def dispatch(self, request: Request, call_next):  # type: ignore[no-untyped-def]
        path = request.scope.get("path", "")
        if path in {PATIENT_PATH, OPERATOR_PATH}:
            request.scope["path"] = f"{path}/"
        return await call_next(request)


def _ui_directory(settings: Settings) -> Path | None:
    candidate = settings.ui_dir or (Path(__file__).resolve().parents[2] / "web" / "static")
    return candidate if (candidate / "index.html").is_file() else None


def _mcp_transport_security(settings: Settings) -> TransportSecuritySettings | None:
    """Arm the SDK DNS-rebinding allowlist when serving off loopback (D25)."""
    loopback = {"127.0.0.1", "localhost", "::1"}
    if settings.host in loopback and not settings.allowed_hosts_list:
        return None
    hosts = settings.allowed_hosts_list or [f"{settings.host}:{settings.port}"]
    normalized = [host if ":" in host else f"{host}:*" for host in hosts]
    origins = [f"http://{host}" for host in hosts] + [f"https://{host}" for host in hosts]
    return TransportSecuritySettings(allowed_hosts=normalized, allowed_origins=origins)


def _allowed_origins(settings: Settings) -> list[str]:
    origins = [
        f"http://127.0.0.1:{settings.port}",
        f"http://localhost:{settings.port}",
    ]
    for host in settings.allowed_hosts_list:
        origins.append(f"http://{host}")
        origins.append(f"https://{host}")
    return origins


def _missing_ui() -> HTMLResponse:
    return HTMLResponse(
        f'<!doctype html><html lang="es"><head><meta charset="utf-8">'
        f"<title>Ceibo Dental</title></head><body><main><h1>Ceibo Dental</h1>"
        f"<p>{UI_MISSING_MESSAGE}</p>"
        f"<p>Clínica ficticia con datos sintéticos — demostración de portafolio.</p>"
        f"</main></body></html>",
        status_code=503,
    )


def create_app(settings: Settings, *, container: Container | None = None) -> FastAPI:
    """Build the FastAPI application around one composition root."""
    owned = container is None
    runtime = container or build_container(settings)
    auth_repo = runtime.auth
    services = AppServices(
        settings=settings,
        container=runtime,
        auth=auth_repo,
        jobs=JobManager(workers=2),
        rag=ClinicRag(runtime),
        owned=owned,
    )
    mcp_mount = build_mcp_mount(
        services.rag,
        RepositoryApiKeyVerifier(auth_repo),
        transport_security=_mcp_transport_security(settings),
    )

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        app.state.services = services
        app.state.allowed_origins = _allowed_origins(settings)
        try:
            async with mcp_mount.lifespan():
                yield
        finally:
            if services.owned:
                runtime.close()

    app = FastAPI(
        title="Ceibo Dental — Conocimiento RAG",
        version=__version__,
        description="API REST local del asistente de conocimiento con acceso por rol.",
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=None,
        redoc_url=None,
        lifespan=lifespan,
        dependencies=[Depends(csrf_dependency)],
    )
    app.state.services = services
    app.state.allowed_origins = _allowed_origins(settings)
    app.state.settings = settings
    app.add_middleware(SecurityHeadersMiddleware)
    app.add_middleware(McpSlashMiddleware)
    install_error_handlers(app)

    for module in (
        health,
        auth,
        query,
        documents,
        jobs,
        evaluation,
        experiments,
        audit,
        traces,
        settings_routes,
        apikeys,
        graph,
        mcp_snippets,
    ):
        app.include_router(module.router, prefix=API_PREFIX)

    app.mount(PATIENT_PATH, mcp_mount.apps[PATIENT_PATH])
    app.mount(OPERATOR_PATH, mcp_mount.apps[OPERATOR_PATH])

    ui_dir = _ui_directory(settings)
    if ui_dir is not None:
        assets = ui_dir / "assets"
        if assets.is_dir():
            app.mount("/assets", StaticFiles(directory=assets), name="assets")

        @app.get("/{path:path}", include_in_schema=False, response_model=None)
        def spa(path: str) -> FileResponse | HTMLResponse | JSONResponse:
            if path.startswith(("api/", "mcp/")):
                return JSONResponse(
                    status_code=404,
                    content={"error": {"code": "not_found", "message": "Ruta no encontrada."}},
                )
            candidate = (ui_dir / path).resolve()
            if path and candidate.is_file() and ui_dir.resolve() in candidate.parents:
                return FileResponse(candidate)
            return FileResponse(ui_dir / "index.html", media_type="text/html")
    else:

        @app.get("/{path:path}", include_in_schema=False, response_model=None)
        def missing_ui(path: str) -> HTMLResponse | JSONResponse:
            if path.startswith(("api/", "mcp/")):
                return JSONResponse(
                    status_code=404,
                    content={"error": {"code": "not_found", "message": "Ruta no encontrada."}},
                )
            return _missing_ui()

    return app


__all__ = ["API_PREFIX", "UI_MISSING_MESSAGE", "create_app"]
