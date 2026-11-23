"""Helpers shared by the REST API tests (T15)."""

from __future__ import annotations

from pathlib import Path

import clinic_rag

SAMPLE = Path(clinic_rag.__file__).parent / "sample_data"
PASSWORDS = {
    "recepcion": "test-recepcion-123",
    "clinician": "test-clinician-123",
    "admin": "test-admin-123",
}


def login(client, username: str = "admin") -> str:
    """Log an operator in and return the CSRF token."""
    response = client.post(
        "/api/v1/auth/login",
        json={"username": username, "password": PASSWORDS[username]},
    )
    assert response.status_code == 200, response.text
    return str(response.json()["csrf_token"])


def csrf_headers(token: str) -> dict[str, str]:
    """Headers required by unsafe session-authenticated requests."""
    return {"X-CSRF-Token": token}


def create_api_key(client, csrf: str, role: str) -> str:
    """Create an API key through the admin session and return the raw token."""
    response = client.post(
        "/api/v1/api-keys",
        json={"name": f"{role}-key", "role": role},
        headers=csrf_headers(csrf),
    )
    assert response.status_code == 201, response.text
    return str(response.json()["key"])


__all__ = ["PASSWORDS", "SAMPLE", "create_api_key", "csrf_headers", "login"]
