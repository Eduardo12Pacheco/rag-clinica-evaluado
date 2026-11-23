"""FastAPI dependencies: application services, auth guards and CSRF (T15)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Any, cast

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import delete, insert, select
from sqlalchemy.engine import Engine

from clinic_rag.adapters.api.auth import Principal, bearer_token, resolve_principal
from clinic_rag.adapters.api.jobs import JobManager
from clinic_rag.adapters.storage.auth_repo import SESSION_COOKIE, AuthRepository
from clinic_rag.adapters.storage.tables import SettingsOverrideRow
from clinic_rag.application.facade import ClinicRag
from clinic_rag.bootstrap import Container
from clinic_rag.config import Settings
from clinic_rag.domain.time import iso_timestamp

# Keys the UI/admin may override in the database; environment always wins (D31).
OVERRIDABLE_KEYS: tuple[str, ...] = (
    "chat_provider",
    "chat_model",
    "embedding_provider",
    "embedding_model",
    "judge",
    "rerank_provider",
    "rerank_top_n",
    "chunker",
    "analyzer",
    "retrieval_mode",
    "k",
    "fetch_k",
    "rrf_k",
    "context_k",
    "include_flagged",
)


@dataclass
class AppServices:
    """Process-wide services shared by every route."""

    settings: Settings
    container: Container
    auth: AuthRepository
    jobs: JobManager
    rag: ClinicRag
    owned: bool = True

    @property
    def engine(self) -> Engine:
        """Return the shared SQLAlchemy engine."""
        return self.container.engine

    @property
    def data_dir(self) -> Path:
        """Return the data directory of this process."""
        return self.settings.data_dir


def get_services(request: Request) -> AppServices:
    """Return the services installed by the application lifespan."""
    services = getattr(request.app.state, "services", None)
    if services is None:  # pragma: no cover - lifespan always runs in tests/serve
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"error": {"code": "not_ready", "message": "La aplicación aún no está lista."}},
        )
    return cast(AppServices, services)


Services = Annotated[AppServices, Depends(get_services)]


def _cookie(request: Request) -> str | None:
    return request.cookies.get(SESSION_COOKIE)


def get_principal(request: Request, services: Services) -> Principal | None:
    """Resolve the caller's credential, if any."""
    headers = {key.lower(): value for key, value in request.headers.items()}
    return resolve_principal(
        services.auth,
        cookie_token=_cookie(request),
        bearer=bearer_token(headers),
    )


OptionalPrincipal = Annotated[Principal | None, Depends(get_principal)]


def require_principal(principal: OptionalPrincipal) -> Principal:
    """Require any authenticated caller (session or API key)."""
    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "unauthorized", "message": "Se requiere iniciar sesión."}},
        )
    return principal


def require_operator(principal: OptionalPrincipal) -> Principal:
    """Require a session or an operator API key (patient keys are rejected)."""
    caller = require_principal(principal)
    if not caller.is_operator:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "forbidden",
                    "message": "Esta credencial no tiene permisos de operador.",
                }
            },
        )
    return caller


def require_admin(principal: OptionalPrincipal) -> Principal:
    """Require an admin browser session."""
    caller = require_principal(principal)
    if not caller.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "forbidden",
                    "message": "Esta acción requiere una sesión de administrador.",
                }
            },
        )
    return caller


PrincipalDep = Annotated[Principal, Depends(require_principal)]
OperatorDep = Annotated[Principal, Depends(require_operator)]
AdminDep = Annotated[Principal, Depends(require_admin)]


def _origin_allowed(request: Request, origin: str) -> bool:
    base = str(request.base_url).rstrip("/")
    allowed = {base}
    for value in request.app.state.allowed_origins:
        allowed.add(value.rstrip("/"))
    return origin.rstrip("/") in allowed


def enforce_csrf(request: Request, services: Services) -> None:
    """Reject unsafe cookie-authenticated requests without a matching CSRF token.

    Bearer-authenticated and unauthenticated requests are exempt here (the
    endpoint's auth dependency still rejects anonymous callers). This dependency
    runs for every route, including the login route (which has no cookie yet).
    """
    if request.method in {"GET", "HEAD", "OPTIONS", "TRACE"}:
        return
    if request.url.path.endswith("/auth/login"):
        return
    authorization = request.headers.get("authorization", "")
    if authorization.lower().startswith("bearer "):
        return
    token = _cookie(request)
    if token is None:
        return
    session = services.auth.resolve_session(token)
    if session is None:
        return
    origin = request.headers.get("origin")
    if origin is not None and not _origin_allowed(request, origin):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "origin_rejected", "message": "Origen no permitido."}},
        )
    supplied = request.headers.get("x-csrf-token")
    if supplied != session.csrf_token:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={"error": {"code": "csrf_failed", "message": "Token CSRF inválido."}},
        )


async def csrf_dependency(request: Request) -> None:
    """Async wrapper so FastAPI can resolve services from the lifespan."""
    services = get_services(request)
    enforce_csrf(request, services)


def load_overrides(engine: Engine) -> dict[str, Any]:
    """Return the database-stored settings overrides."""
    with engine.connect() as conn:
        rows = conn.execute(select(SettingsOverrideRow)).all()
    return {str(row._mapping["key"]): row._mapping["value"] for row in rows}


def save_overrides(
    engine: Engine, updates: dict[str, Any], *, actor: str, clock: Any
) -> dict[str, Any]:
    """Validate and persist a partial settings update; return the merged overrides."""
    unknown = sorted(set(updates) - set(OVERRIDABLE_KEYS))
    if unknown:
        raise ValueError(f"settings keys are not overridable: {', '.join(unknown)}")
    now = iso_timestamp(clock.now())
    with engine.begin() as conn:
        for key, value in updates.items():
            conn.execute(delete(SettingsOverrideRow).where(SettingsOverrideRow.key == key))
            conn.execute(
                insert(SettingsOverrideRow).values(
                    key=key, value=value, updated_at=now, updated_by=actor
                )
            )
    return load_overrides(engine)


def effective_settings(settings: Settings, overrides: dict[str, Any]) -> Settings:
    """Apply DB overrides below environment values and above defaults."""
    return settings.effective(overrides)


def settings_sources(settings: Settings, overrides: dict[str, Any]) -> dict[str, str]:
    """Return ``env``/``db``/``default`` for every setting key."""
    sources: dict[str, str] = {}
    for key in type(settings).model_fields:
        if key in settings.model_fields_set:
            sources[key] = "env"
        elif key in overrides:
            sources[key] = "db"
        else:
            sources[key] = "default"
    return sources


__all__ = [
    "OVERRIDABLE_KEYS",
    "AdminDep",
    "AppServices",
    "OperatorDep",
    "PrincipalDep",
    "Services",
    "csrf_dependency",
    "effective_settings",
    "enforce_csrf",
    "get_principal",
    "get_services",
    "load_overrides",
    "require_admin",
    "require_operator",
    "require_principal",
    "save_overrides",
    "settings_sources",
]
