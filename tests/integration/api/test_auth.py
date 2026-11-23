"""Login, sessions, CSRF, rate limiting and logout (T15 acceptance)."""

from __future__ import annotations

from clinic_rag.adapters.api.routes.auth import LOGIN_LIMIT, reset_login_limiter
from support.api_client import PASSWORDS, csrf_headers, login


def test_wrong_password_returns_401_and_audits_the_failure(client) -> None:
    response = client.post(
        "/api/v1/auth/login", json={"username": "admin", "password": "wrong-password"}
    )

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "invalid_credentials"
    login(client)
    audit = client.get("/api/v1/audit").json()
    assert any(item["event"] == "auth.failed" for item in audit["items"])


def test_login_sets_httponly_samesite_cookie_and_returns_csrf(client) -> None:
    reset_login_limiter()
    response = client.post(
        "/api/v1/auth/login",
        json={"username": "recepcion", "password": PASSWORDS["recepcion"]},
    )

    assert response.status_code == 200
    cookie = response.headers["set-cookie"]
    assert "clinic_session=" in cookie
    assert "HttpOnly" in cookie
    assert "SameSite=lax" in cookie.replace("samesite", "SameSite")
    assert response.json()["csrf_token"]
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["kind"] == "session"
    assert me.json()["role"] == "recepcion"
    assert me.json()["retrieval_roles"] == ["patient", "operator"]


def test_sixth_failed_login_is_rate_limited(client) -> None:
    reset_login_limiter()
    for _ in range(LOGIN_LIMIT):
        client.post("/api/v1/auth/login", json={"username": "ghost", "password": "nope"})
    limited = client.post("/api/v1/auth/login", json={"username": "ghost", "password": "nope"})

    assert limited.status_code == 429
    assert limited.json()["error"]["code"] == "rate_limited"
    reset_login_limiter()


def test_protected_route_requires_authentication(client) -> None:
    assert client.get("/api/v1/documents").status_code == 401
    assert client.post("/api/v1/query", json={"question": "hola"}).status_code == 401


def test_unsafe_session_requests_require_the_csrf_header(client) -> None:
    csrf = login(client)
    body = {"question": "¿Cuánto cuesta la limpieza dental?"}

    missing = client.post("/api/v1/query", json=body)
    allowed = client.post("/api/v1/query", json=body, headers=csrf_headers(csrf))

    assert missing.status_code == 403
    assert missing.json()["error"]["code"] == "csrf_failed"
    assert allowed.status_code == 200
    assert allowed.json()["status"] == "answered"


def test_mismatching_origin_is_rejected_for_cookie_sessions(client) -> None:
    csrf = login(client)
    response = client.post(
        "/api/v1/query",
        json={"question": "¿Cuál es el horario?"},
        headers={**csrf_headers(csrf), "Origin": "http://evil.example"},
    )

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "origin_rejected"


def test_logout_invalidates_the_session_cookie(client) -> None:
    csrf = login(client)
    logout = client.post("/api/v1/auth/logout", headers=csrf_headers(csrf))

    assert logout.status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401
    assert client.get("/api/v1/documents").status_code == 401


def test_bearer_requests_are_exempt_from_csrf_and_cookies_are_ignored(client) -> None:
    csrf = login(client)
    key_response = client.post(
        "/api/v1/api-keys",
        json={"name": "bearer-key", "role": "patient"},
        headers=csrf_headers(csrf),
    )
    key = key_response.json()["key"]
    # Keep the session cookie: bearer takes precedence and skips CSRF.
    response = client.post(
        "/api/v1/query",
        json={"question": "¿Cuánto cuesta la limpieza dental?"},
        headers={"Authorization": f"Bearer {key}"},
    )

    assert response.status_code == 200
    assert response.json()["role"] == "patient"
