"""OpenAI key storage (D45/S60): env precedence, 0600 file, write-only status."""

from __future__ import annotations

import os
import stat
import sys
from pathlib import Path

import pytest

from clinic_rag.adapters.secrets import (
    OPENAI_KEY_ENV,
    clear_openai_key,
    get_openai_key,
    openai_key_path,
    openai_key_status,
    save_openai_key,
)
from clinic_rag.domain.errors import ConfigError
from clinic_rag.domain.redact import redact

KEY = "s" + "k-" + "demo-" + "0123456789abcdef" * 2


@pytest.fixture(autouse=True)
def _clear_env(monkeypatch: pytest.MonkeyPatch) -> None:
    """Never let the executor's real key leak into a test."""
    monkeypatch.delenv(OPENAI_KEY_ENV, raising=False)


def test_status_is_none_without_env_or_file(tmp_home: Path) -> None:
    status = openai_key_status(tmp_home)
    assert status.configured is False
    assert status.source == "none"
    assert get_openai_key(tmp_home) is None


def test_save_creates_a_0600_file_and_reports_file_source(tmp_home: Path) -> None:
    status = save_openai_key(tmp_home, KEY)
    path = openai_key_path(tmp_home)
    assert status.configured is True
    assert status.source == "file"
    assert path.read_text(encoding="utf-8") == KEY
    if sys.platform != "win32":
        mode = stat.S_IMODE(os.stat(path).st_mode)
        assert mode == 0o600
        assert stat.S_IMODE(os.stat(path.parent).st_mode) == 0o700
    assert get_openai_key(tmp_home) == KEY
    assert openai_key_status(tmp_home).source == "file"


def test_env_wins_over_the_file(tmp_home: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    save_openai_key(tmp_home, KEY)
    env_key = "s" + "k-" + "env-" + "0123456789abcdef" * 2
    monkeypatch.setenv(OPENAI_KEY_ENV, env_key)
    assert get_openai_key(tmp_home) == env_key
    status = openai_key_status(tmp_home)
    assert status.configured is True
    assert status.source == "env"


def test_status_never_contains_the_key(tmp_home: Path) -> None:
    save_openai_key(tmp_home, KEY)
    payload = openai_key_status(tmp_home).model_dump_json()
    assert KEY not in payload
    assert "sk-" not in payload
    assert KEY not in repr(openai_key_status(tmp_home))


def test_clear_removes_the_file(tmp_home: Path) -> None:
    save_openai_key(tmp_home, KEY)
    assert clear_openai_key(tmp_home) is True
    assert get_openai_key(tmp_home) is None
    assert openai_key_path(tmp_home).exists() is False
    assert clear_openai_key(tmp_home) is False


@pytest.mark.parametrize("bad_key", ["", "   ", "line\nbreak", "sk-with\nnewline"])
def test_save_rejects_empty_or_multiline_keys(tmp_home: Path, bad_key: str) -> None:
    with pytest.raises(ConfigError):
        save_openai_key(tmp_home, bad_key)
    assert openai_key_path(tmp_home).exists() is False


def test_save_whitespace_is_trimmed(tmp_home: Path) -> None:
    save_openai_key(tmp_home, f"  {KEY}  ")
    assert get_openai_key(tmp_home) == KEY


def test_redaction_hides_the_stored_key(tmp_home: Path) -> None:
    save_openai_key(tmp_home, KEY)
    assert KEY not in redact(f"Authorization: Bearer {KEY}")
