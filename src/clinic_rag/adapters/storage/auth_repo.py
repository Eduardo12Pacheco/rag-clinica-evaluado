"""Operator accounts, sessions and API keys in SQLite (D23, T15).

Passwords are hashed with argon2id. Session tokens are random 32-byte urlsafe
strings of which only the SHA-256 digest is stored; CSRF tokens are per-session.
API keys use the ``ckr_`` format and are also stored as a digest, so a leaked
database cannot be replayed. Every timestamps is UTC ISO-8601 with milliseconds.
"""

from __future__ import annotations

import hashlib
import secrets
import string
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError, VerifyMismatchError
from sqlalchemy import delete, insert, select, update
from sqlalchemy.engine import Engine

from clinic_rag.adapters.storage.clock import SystemClock
from clinic_rag.adapters.storage.tables import ApiKeyRow, SessionRow, UserRow
from clinic_rag.application.ports import ClockPort
from clinic_rag.domain.time import iso_timestamp

OPERATOR_ROLES: tuple[str, ...] = ("recepcion", "clinician", "admin")
SESSION_COOKIE = "clinic_session"
SESSION_IDLE = timedelta(hours=8)
SESSION_ABSOLUTE = timedelta(hours=24)
API_KEY_PREFIX = "ckr_"

_password_hasher = PasswordHasher()


class UserExistsError(ValueError):
    """Raised when an operator username is already taken."""

    def __init__(self, username: str) -> None:
        super().__init__(f"operator {username!r} already exists")


@dataclass(frozen=True)
class UserRecord:
    """One local operator account (never carries the password hash)."""

    id: str
    username: str
    role: str
    disabled: bool
    created_at: str


@dataclass(frozen=True)
class SessionRecord:
    """A resolved session: its user and the CSRF token the client must echo."""

    user: UserRecord
    csrf_token: str
    created_at: str
    expires_at: str


@dataclass(frozen=True)
class ApiKeyRecord:
    """One API key row (never carries the raw key or its digest)."""

    id: str
    name: str
    role: str
    prefix: str
    created_at: str
    last_used_at: str | None = None
    revoked_at: str | None = None


@dataclass(frozen=True)
class CreatedApiKey:
    """An API key returned exactly once at creation time."""

    key: str
    record: ApiKeyRecord


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _parse(moment: str) -> datetime:
    return datetime.fromisoformat(moment.replace("Z", "+00:00")).astimezone(UTC)


USER_COLUMNS = (
    UserRow.id,
    UserRow.username,
    UserRow.role,
    UserRow.disabled,
    UserRow.created_at,
)


def _user_from_row(row: object) -> UserRecord:
    mapping = row._mapping  # type: ignore[attr-defined]
    return UserRecord(
        id=str(mapping["id"]),
        username=str(mapping["username"]),
        role=str(mapping["role"]),
        disabled=bool(mapping["disabled"]),
        created_at=str(mapping["created_at"]),
    )


def _key_from_row(row: object) -> ApiKeyRecord:
    mapping = row._mapping  # type: ignore[attr-defined]
    return ApiKeyRecord(
        id=str(mapping["id"]),
        name=str(mapping["name"]),
        role=str(mapping["role"]),
        prefix=str(mapping["prefix"]),
        created_at=str(mapping["created_at"]),
        last_used_at=str(mapping["last_used_at"]) if mapping["last_used_at"] else None,
        revoked_at=str(mapping["revoked_at"]) if mapping["revoked_at"] else None,
    )


class AuthRepository:
    """SQLite-backed accounts, cookie sessions and bearer API keys."""

    def __init__(self, engine: Engine, *, clock: ClockPort | None = None) -> None:
        self._engine = engine
        self._clock = clock or SystemClock()

    # ------------------------------------------------------------------ users
    def create_user(
        self, username: str, role: Literal["recepcion", "clinician", "admin"], password: str
    ) -> UserRecord:
        """Create one operator account with an argon2id password hash."""
        if role not in OPERATOR_ROLES:
            raise ValueError(f"invalid operator role: {role!r}")
        if not username.strip():
            raise ValueError("username must not be empty")
        if not password:
            raise ValueError("password must not be empty")
        now = iso_timestamp(self._clock.now())
        record = UserRecord(
            id=f"usr_{secrets.token_hex(8)}",
            username=username.strip(),
            role=role,
            disabled=False,
            created_at=now,
        )
        with self._engine.begin() as conn:
            exists = conn.execute(
                select(UserRow.id).where(UserRow.username == record.username)
            ).first()
            if exists is not None:
                raise UserExistsError(record.username)
            conn.execute(
                insert(UserRow).values(
                    id=record.id,
                    username=record.username,
                    role=record.role,
                    password_hash=_password_hasher.hash(password),
                    disabled=False,
                    created_at=now,
                )
            )
        return record

    def list_users(self) -> list[UserRecord]:
        """Return every operator account ordered by username."""
        with self._engine.connect() as conn:
            rows = conn.execute(select(*USER_COLUMNS).order_by(UserRow.username)).all()
        return [_user_from_row(row) for row in rows]

    def get_user(self, user_id: str) -> UserRecord | None:
        """Return one account by id."""
        with self._engine.connect() as conn:
            row = conn.execute(select(*USER_COLUMNS).where(UserRow.id == user_id)).first()
        return _user_from_row(row) if row is not None else None

    def get_user_by_username(self, username: str) -> UserRecord | None:
        """Return one account by username."""
        with self._engine.connect() as conn:
            row = conn.execute(select(*USER_COLUMNS).where(UserRow.username == username)).first()
        return _user_from_row(row) if row is not None else None

    def authenticate(self, username: str, password: str) -> UserRecord | None:
        """Verify a username/password pair, rejecting disabled accounts."""
        with self._engine.connect() as conn:
            row = conn.execute(
                select(*USER_COLUMNS, UserRow.password_hash).where(UserRow.username == username)
            ).first()
        if row is None:
            return None
        mapping = row._mapping
        if bool(mapping["disabled"]):
            return None
        try:
            valid = _password_hasher.verify(str(mapping["password_hash"]), password)
        except (VerifyMismatchError, VerificationError, ValueError):
            return None
        if not valid:
            return None
        return _user_from_row(row)

    # --------------------------------------------------------------- sessions
    def create_session(self, user: UserRecord) -> tuple[str, SessionRecord]:
        """Create a session and return the raw cookie token plus its record."""
        now = self._clock.now()
        token = secrets.token_urlsafe(32)
        csrf = secrets.token_urlsafe(24)
        record = SessionRecord(
            user=user,
            csrf_token=csrf,
            created_at=iso_timestamp(now),
            expires_at=iso_timestamp(now + SESSION_ABSOLUTE),
        )
        with self._engine.begin() as conn:
            conn.execute(
                insert(SessionRow).values(
                    token_hash=_hash_token(token),
                    user_id=user.id,
                    csrf_token=csrf,
                    created_at=record.created_at,
                    last_seen=record.created_at,
                    expires_at=record.expires_at,
                )
            )
        return token, record

    def resolve_session(self, token: str, *, touch: bool = True) -> SessionRecord | None:
        """Resolve a cookie token, enforcing idle and absolute timeouts."""
        now = self._clock.now()
        token_hash = _hash_token(token)
        with self._engine.begin() as conn:
            row = conn.execute(
                select(
                    SessionRow.token_hash,
                    SessionRow.csrf_token,
                    SessionRow.created_at,
                    SessionRow.last_seen,
                    SessionRow.expires_at,
                    *USER_COLUMNS,
                )
                .join(UserRow, SessionRow.user_id == UserRow.id)
                .where(SessionRow.token_hash == token_hash)
            ).first()
            if row is None:
                return None
            session = row._mapping
            user = _user_from_row(row)
            if user.disabled:
                return None
            if _parse(str(session["expires_at"])) <= now:
                return None
            if _parse(str(session["last_seen"])) + SESSION_IDLE <= now:
                return None
            if touch:
                conn.execute(
                    update(SessionRow)
                    .where(SessionRow.token_hash == token_hash)
                    .values(last_seen=iso_timestamp(now))
                )
        return SessionRecord(
            user=user,
            csrf_token=str(session["csrf_token"]),
            created_at=str(session["created_at"]),
            expires_at=str(session["expires_at"]),
        )

    def delete_session(self, token: str) -> None:
        """Invalidate one session token (logout)."""
        with self._engine.begin() as conn:
            conn.execute(delete(SessionRow).where(SessionRow.token_hash == _hash_token(token)))

    # --------------------------------------------------------------- API keys
    def create_api_key(self, name: str, role: Literal["patient", "operator"]) -> CreatedApiKey:
        """Create a role-bound API key; the raw key is only returned here."""
        if role not in {"patient", "operator"}:
            raise ValueError(f"invalid API key role: {role!r}")
        if not name.strip():
            raise ValueError("name must not be empty")
        raw = f"{API_KEY_PREFIX}{secrets.token_urlsafe(24)}"
        now = iso_timestamp(self._clock.now())
        record = ApiKeyRecord(
            id=f"key_{secrets.token_hex(8)}",
            name=name.strip(),
            role=role,
            prefix=raw[:12],
            created_at=now,
        )
        with self._engine.begin() as conn:
            conn.execute(
                insert(ApiKeyRow).values(
                    id=record.id,
                    name=record.name,
                    role=record.role,
                    prefix=record.prefix,
                    key_hash=_hash_token(raw),
                    created_at=now,
                )
            )
        return CreatedApiKey(key=raw, record=record)

    def list_api_keys(self) -> list[ApiKeyRecord]:
        """Return every API key row (digests are never exposed)."""
        with self._engine.connect() as conn:
            rows = conn.execute(select(ApiKeyRow).order_by(ApiKeyRow.created_at)).all()
        return [_key_from_row(row) for row in rows]

    def revoke_api_key(self, key_id: str) -> bool:
        """Revoke one API key, returning whether a live key was updated."""
        now = iso_timestamp(self._clock.now())
        with self._engine.begin() as conn:
            result = conn.execute(
                update(ApiKeyRow)
                .where(ApiKeyRow.id == key_id, ApiKeyRow.revoked_at.is_(None))
                .values(revoked_at=now)
            )
        return bool(result.rowcount)

    def verify_api_key(self, token: str) -> str | None:
        """Return the fixed role of a live API key, or ``None`` when invalid."""
        if not token.startswith(API_KEY_PREFIX):
            return None
        now = iso_timestamp(self._clock.now())
        with self._engine.begin() as conn:
            row = conn.execute(
                select(ApiKeyRow).where(ApiKeyRow.key_hash == _hash_token(token))
            ).first()
            if row is None:
                return None
            mapping = row._mapping
            if mapping["revoked_at"] is not None:
                return None
            conn.execute(
                update(ApiKeyRow).where(ApiKeyRow.id == str(mapping["id"])).values(last_used_at=now)
            )
        return str(mapping["role"])


def ensure_demo_users(
    repo: AuthRepository, passwords: dict[str, str] | None = None
) -> dict[str, str]:
    """Create the three demo operators; return the credentials shown once."""
    alphabet = string.ascii_letters + string.digits
    credentials: dict[str, str] = {}
    for username, role in (
        ("recepcion", "recepcion"),
        ("clinician", "clinician"),
        ("admin", "admin"),
    ):
        password = (passwords or {}).get(username) or "".join(
            secrets.choice(alphabet) for _ in range(16)
        )
        if repo.get_user_by_username(username) is None:
            repo.create_user(username, role, password)  # type: ignore[arg-type]
        credentials[username] = password
    return credentials


__all__ = [
    "API_KEY_PREFIX",
    "OPERATOR_ROLES",
    "SESSION_COOKIE",
    "ApiKeyRecord",
    "AuthRepository",
    "CreatedApiKey",
    "SessionRecord",
    "UserExistsError",
    "UserRecord",
    "ensure_demo_users",
]
