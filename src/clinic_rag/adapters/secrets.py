"""OpenAI API key storage (S60/D45).

The key is read from ``OPENAI_API_KEY`` first and from
``${CLINIC_HOME}/secrets/openai_api_key`` second. The file is created with
``0600`` permissions on POSIX (user-only ACL on Windows) and is never exposed by
a status payload: callers only learn whether a key is configured and where it
came from.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

from clinic_rag.domain.errors import ConfigError

OPENAI_KEY_ENV = "OPENAI_API_KEY"
SECRETS_DIRNAME = "secrets"
OPENAI_KEY_FILENAME = "openai_api_key"


class SecretStatus(BaseModel):
    """Write-only view of one secret: configured plus its source, never the value."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    configured: bool = False
    source: Literal["env", "file", "none"] = "none"


def openai_key_path(home: Path) -> Path:
    """Return the path of the file-backed OpenAI key for a data directory."""
    return home / SECRETS_DIRNAME / OPENAI_KEY_FILENAME


def _env_key() -> str | None:
    value = os.environ.get(OPENAI_KEY_ENV, "").strip()
    return value or None


def _file_key(home: Path) -> str | None:
    path = openai_key_path(home)
    try:
        value = path.read_text(encoding="utf-8").strip()
    except (FileNotFoundError, IsADirectoryError, OSError):
        return None
    return value or None


def get_openai_key(home: Path) -> str | None:
    """Return the effective key (environment wins) or ``None`` when unset."""
    return _env_key() or _file_key(home)


def openai_key_status(home: Path) -> SecretStatus:
    """Return whether a key is configured and its source, never the key itself."""
    if _env_key() is not None:
        return SecretStatus(configured=True, source="env")
    if _file_key(home) is not None:
        return SecretStatus(configured=True, source="file")
    return SecretStatus(configured=False, source="none")


def _ensure_secrets_dir(home: Path) -> Path:
    directory = home / SECRETS_DIRNAME
    directory.mkdir(parents=True, exist_ok=True)
    if sys.platform != "win32":
        os.chmod(directory, 0o700)
    return directory


def save_openai_key(home: Path, api_key: str) -> SecretStatus:
    """Persist the key atomically with ``0600`` permissions (write-only secret)."""
    key = api_key.strip()
    if not key:
        raise ConfigError("The OpenAI API key must not be empty.")
    if any(char in key for char in ("\n", "\r", "\x00")):
        raise ConfigError("The OpenAI API key must be a single line without NUL bytes.")
    directory = _ensure_secrets_dir(home)
    path = directory / OPENAI_KEY_FILENAME
    descriptor, temp_name = tempfile.mkstemp(prefix=".openai-key-", dir=directory)
    temp_path = Path(temp_name)
    try:
        if sys.platform != "win32":
            os.fchmod(descriptor, 0o600)
        with os.fdopen(descriptor, "w", encoding="utf-8") as handle:
            handle.write(key)
            handle.flush()
            os.fsync(handle.fileno())
        os.replace(temp_path, path)
        if sys.platform != "win32":
            os.chmod(path, 0o600)
    except BaseException:
        temp_path.unlink(missing_ok=True)
        raise
    return SecretStatus(configured=True, source="file")


def clear_openai_key(home: Path) -> bool:
    """Delete the file-backed key; return whether a file was removed."""
    path = openai_key_path(home)
    try:
        path.unlink()
    except FileNotFoundError:
        return False
    return True
