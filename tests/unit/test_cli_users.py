"""``clinic-rag users`` and ``seed --demo-users`` with real auth rows (T15)."""

from __future__ import annotations

import re
from pathlib import Path

from typer.testing import CliRunner

from clinic_rag.adapters.cli.main import app

runner = CliRunner()
PASSWORD_ENV = "CLINIC_TEST_PASSWORD"


def _invoke(home: Path, *args: str, env: dict[str, str] | None = None):
    return runner.invoke(
        app,
        ["--home", str(home), "--fake", *args],
        env={PASSWORD_ENV: "secret-password-123", **(env or {})},
    )


def test_users_add_list_and_apikey_lifecycle(tmp_path: Path) -> None:
    added = _invoke(
        tmp_path, "users", "add", "alice", "--role", "clinician", "--password-env", PASSWORD_ENV
    )
    listed = _invoke(tmp_path, "users", "list")
    created = _invoke(tmp_path, "users", "apikey", "create", "--name", "ci", "--role", "patient")
    keys = _invoke(tmp_path, "users", "apikey", "list")

    assert added.exit_code == 0, added.stdout
    assert "created alice (clinician)" in added.stdout
    assert "alice" in listed.stdout
    assert created.exit_code == 0, created.stdout
    token = next(line for line in created.stdout.splitlines() if line.startswith("ckr_"))
    assert len(token) > 20
    match = re.search(r"key_[0-9a-f]+", keys.stdout)
    assert match is not None
    key_id = match.group(0)

    revoked = _invoke(tmp_path, "users", "apikey", "revoke", key_id)
    assert revoked.exit_code == 0, revoked.stdout
    assert f"revoked {key_id}" in revoked.stdout


def test_users_add_rejects_duplicates_and_invalid_roles(tmp_path: Path) -> None:
    first = _invoke(
        tmp_path, "users", "add", "bob", "--role", "admin", "--password-env", PASSWORD_ENV
    )
    duplicate = _invoke(
        tmp_path, "users", "add", "bob", "--role", "admin", "--password-env", PASSWORD_ENV
    )
    invalid = _invoke(
        tmp_path, "users", "add", "eve", "--role", "root", "--password-env", PASSWORD_ENV
    )

    assert first.exit_code == 0
    assert duplicate.exit_code == 1
    assert "already exists" in (duplicate.stderr or duplicate.stdout)
    assert invalid.exit_code == 2


def test_seed_demo_users_uses_env_passwords_and_creates_rows(tmp_path: Path) -> None:
    env = {"CLINIC_E2E_PASSWORDS": ("recepcion=recepcion-pw,clinician=clinician-pw,admin=admin-pw")}
    seeded = _invoke(tmp_path, "seed", "--demo-users", env=env)
    listed = _invoke(tmp_path, "users", "list")

    assert seeded.exit_code == 0, seeded.stdout
    for username in ("recepcion", "clinician", "admin"):
        assert username in seeded.stdout
        assert username in listed.stdout
    assert "recepcion-pw" not in listed.stdout
