"""Login, logout and current-principal endpoints (D23, T15)."""

from __future__ import annotations

import threading
import time
from typing import Any

from fastapi import APIRouter, HTTPException, Request, Response, status

from clinic_rag.adapters.api.auth import bearer_token
from clinic_rag.adapters.api.deps import OptionalPrincipal, Services, get_services
from clinic_rag.adapters.api.schemas import LoginRequest
from clinic_rag.adapters.storage.auth_repo import SESSION_ABSOLUTE, SESSION_COOKIE

router = APIRouter(prefix="/auth", tags=["auth"])

LOGIN_LIMIT = 5
LOGIN_WINDOW_SECONDS = 15 * 60

_lock = threading.Lock()
_failures: dict[tuple[str, str], list[float]] = {}


def _client_ip(request: Request) -> str:
    return request.client.host if request.client is not None else "unknown"


def _recent_failures(key: tuple[str, str]) -> list[float]:
    cutoff = time.monotonic() - LOGIN_WINDOW_SECONDS
    return [stamp for stamp in _failures.get(key, []) if stamp >= cutoff]


def _limited(key: tuple[str, str]) -> bool:
    with _lock:
        return len(_recent_failures(key)) >= LOGIN_LIMIT


def _record_failure(key: tuple[str, str]) -> None:
    with _lock:
        _failures[key] = [*_recent_failures(key), time.monotonic()]


def _clear_failures(key: tuple[str, str]) -> None:
    with _lock:
        _failures.pop(key, None)


def reset_login_limiter() -> None:
    """Clear the in-memory login limiter (tests)."""
    with _lock:
        _failures.clear()


@router.post("/login")
def login(body: LoginRequest, request: Request, response: Response) -> dict[str, Any]:
    """Verify a local account and set the HttpOnly session cookie."""
    services = get_services(request)
    key = (body.username, _client_ip(request))
    if _limited(key):
        services.container.audit.append(
            "api", "auth.failed", body.username, {"reason": "rate_limited"}
        )
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "error": {
                    "code": "rate_limited",
                    "message": "Demasiados intentos fallidos. Intente más tarde.",
                }
            },
        )
    user = services.auth.authenticate(body.username, body.password)
    if user is None:
        _record_failure(key)
        services.container.audit.append(
            "api", "auth.failed", body.username, {"reason": "invalid_credentials"}
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={
                "error": {
                    "code": "invalid_credentials",
                    "message": "Usuario o contraseña incorrectos.",
                }
            },
        )
    _clear_failures(key)
    token, session = services.auth.create_session(user)
    secure = request.headers.get("x-forwarded-proto", "").lower() == "https"
    response.set_cookie(
        SESSION_COOKIE,
        token,
        max_age=int(SESSION_ABSOLUTE.total_seconds()),
        httponly=True,
        samesite="lax",
        secure=secure,
        path="/",
    )
    services.container.audit.append("api", "auth.login", user.username, {"role": user.role})
    return {
        "user": {"username": user.username, "role": user.role},
        "csrf_token": session.csrf_token,
    }


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    request: Request, response: Response, services: Services, principal: OptionalPrincipal
) -> Response:
    """Invalidate the current cookie session."""
    if principal is not None and principal.kind == "api_key":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={
                "error": {
                    "code": "session_required",
                    "message": "El cierre de sesión solo aplica a sesiones del navegador.",
                }
            },
        )
    token = request.cookies.get(SESSION_COOKIE)
    if token:
        services.auth.delete_session(token)
    if principal is not None:
        services.container.audit.append("api", "auth.logout", principal.name, {})
    response.delete_cookie(SESSION_COOKIE, path="/")
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me")
def me(request: Request, services: Services, principal: OptionalPrincipal) -> dict[str, Any]:
    """Return the caller's kind, role and (for sessions) CSRF token."""
    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail={"error": {"code": "unauthorized", "message": "Se requiere iniciar sesión."}},
        )
    payload: dict[str, Any] = {
        "kind": principal.kind,
        "name": principal.name,
        "role": principal.role,
        "retrieval_roles": [role.value for role in principal.retrieval_roles],
    }
    if principal.csrf_token is not None:
        payload["csrf_token"] = principal.csrf_token
    key = bearer_token({k.lower(): v for k, v in request.headers.items()})
    if key is not None:
        payload["key_prefix"] = key[:12]
    return payload


__all__ = ["reset_login_limiter", "router"]
