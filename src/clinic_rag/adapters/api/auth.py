"""Authentication principals for the REST API (S44, D23, T15).

A principal is either a browser session (operator role, may choose patient or
operator clearance per request) or a role-bound API key (fixed clearance). The
role is always resolved from the credential, never from request content.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from clinic_rag.adapters.storage.auth_repo import AuthRepository
from clinic_rag.domain.models import Role


@dataclass(frozen=True)
class Principal:
    """Authenticated caller with the retrieval roles its credential may use."""

    kind: Literal["session", "api_key"]
    name: str
    role: str
    retrieval_roles: tuple[Role, ...]
    csrf_token: str | None = None
    user_id: str | None = None

    @property
    def is_admin(self) -> bool:
        """Return whether a browser session belongs to an admin operator."""
        return self.kind == "session" and self.role == "admin"

    @property
    def is_operator(self) -> bool:
        """Return whether the credential may use operator endpoints."""
        return Role.OPERATOR in self.retrieval_roles

    def retrieval_role(self, requested: str | None) -> Role:
        """Resolve the retrieval role for a query request.

        API keys ignore the request field (their role is fixed); sessions may
        choose any role their credential advertises. An unavailable role never
        widens: it falls back to the narrowest advertised role.
        """
        if requested is None:
            return self.retrieval_roles[0]
        candidate = Role(requested)
        if self.kind == "api_key":
            return self.retrieval_roles[0]
        return candidate if candidate in self.retrieval_roles else self.retrieval_roles[0]


def bearer_token(headers: dict[str, str]) -> str | None:
    """Extract a bearer token from normalized headers."""
    value = headers.get("authorization")
    if not value:
        return None
    scheme, _, token = value.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


def resolve_principal(
    auth: AuthRepository, *, cookie_token: str | None, bearer: str | None
) -> Principal | None:
    """Resolve a bearer key first, then a session cookie, to a principal."""
    if bearer is not None:
        role = auth.verify_api_key(bearer)
        if role is None:
            return None
        retrieval = (Role.PATIENT,) if role == "patient" else (Role.OPERATOR,)
        return Principal(
            kind="api_key", name=f"apikey:{role}", role=role, retrieval_roles=retrieval
        )
    if cookie_token is None:
        return None
    session = auth.resolve_session(cookie_token)
    if session is None:
        return None
    return Principal(
        kind="session",
        name=session.user.username,
        role=session.user.role,
        retrieval_roles=(Role.PATIENT, Role.OPERATOR),
        csrf_token=session.csrf_token,
        user_id=session.user.id,
    )


__all__ = ["Principal", "bearer_token", "resolve_principal"]
