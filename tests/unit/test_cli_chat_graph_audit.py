"""CLI ``chat``, ``graph``, ``audit`` and ``users`` commands (T11)."""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from typer.testing import CliRunner

from clinic_rag.adapters.cli.main import app

runner = CliRunner()
SMOKE = Path(__file__).resolve().parent.parent / "fixtures" / "smoke.txt"


def _invoke(home: Path, *args: str):
    return runner.invoke(app, ["--home", str(home), "--fake", *args])


@pytest.fixture(scope="module")
def seeded_home(tmp_path_factory: pytest.TempPathFactory) -> Path:
    home = tmp_path_factory.mktemp("chat-home")
    result = _invoke(home, "seed")
    assert result.exit_code == 0, result.output + str(result.exception)
    return home


def test_chat_script_answers_both_smoke_questions(seeded_home: Path) -> None:
    result = _invoke(seeded_home, "chat", "--script", str(SMOKE))

    assert result.exit_code == 0, result.output + str(result.exception)
    assert result.output.count("tú>") == 2
    assert result.output.count("answered") == 2
    assert "$40.00" in result.output


def test_chat_script_supports_role_and_trace_commands(seeded_home: Path, tmp_path: Path) -> None:
    script = tmp_path / "operator.txt"
    script.write_text(
        "# switch to operator and enable the trace\n"
        "/role operator\n"
        "/trace\n"
        "¿Cuál es el teléfono interno de escalamiento de recepción?\n",
        encoding="utf-8",
    )
    result = _invoke(seeded_home, "chat", "--script", str(script))

    assert result.exit_code == 0, result.output + str(result.exception)
    assert "+593 99 000 0777" in result.output
    assert "retrieve_one" in result.output


def test_chat_on_an_unseeded_home_exits_3(tmp_path: Path) -> None:
    result = _invoke(tmp_path, "chat", "--script", str(SMOKE))

    assert result.exit_code == 3
    assert "Ejecute clinic-rag seed" in result.output


def test_graph_mermaid_contains_the_pipeline_nodes(seeded_home: Path) -> None:
    result = _invoke(seeded_home, "graph", "--mermaid")

    assert result.exit_code == 0, result.output + str(result.exception)
    for node in ("guard_input", "retrieve_one", "validate_citations", "finalize"):
        assert node in result.output


def test_graph_write_and_check_drift(seeded_home: Path, tmp_path: Path, monkeypatch) -> None:
    monkeypatch.chdir(tmp_path)
    target = tmp_path / "docs" / "graph.md"
    written = _invoke(seeded_home, "graph", "--mermaid", "--write", str(target))
    assert written.exit_code == 0, written.output + str(written.exception)
    monkeypatch.chdir(tmp_path)
    assert _invoke(seeded_home, "graph", "--check").exit_code == 0

    target.write_text("stale\n", encoding="utf-8")
    drifted = _invoke(seeded_home, "graph", "--check")
    assert drifted.exit_code == 4
    assert "out of date" in drifted.output


def test_graph_without_an_action_exits_2(seeded_home: Path) -> None:
    assert _invoke(seeded_home, "graph").exit_code == 2


def test_audit_verify_and_tail(seeded_home: Path) -> None:
    verified = _invoke(seeded_home, "audit", "verify")
    tail = _invoke(seeded_home, "audit", "tail", "-n", "2")

    assert verified.exit_code == 0, verified.output + str(verified.exception)
    assert "Cadena íntegra" in verified.output
    assert tail.exit_code == 0, tail.output + str(tail.exception)
    assert "query.answered" in tail.output


def test_audit_verify_detects_tampering(seeded_home: Path) -> None:
    database = sqlite3.connect(seeded_home / "clinic.db")
    try:
        database.execute("DROP TRIGGER IF EXISTS audit_no_update")
        database.execute("UPDATE audit_events SET actor = 'tampered' WHERE seq = 1")
        database.commit()
    finally:
        database.close()

    result = _invoke(seeded_home, "audit", "verify")

    assert result.exit_code == 1
    assert "Cadena alterada en el evento #1" in result.output


def test_users_commands_are_available_after_t15(tmp_path: Path) -> None:
    listed = _invoke(tmp_path, "users", "list")
    added = runner.invoke(
        app,
        [
            "--home",
            str(tmp_path),
            "--fake",
            "users",
            "add",
            "ana",
            "--role",
            "recepcion",
            "--password-env",
            "T15_PASSWORD",
        ],
        env={"T15_PASSWORD": "secret-password-123"},
    )

    assert listed.exit_code == 0
    assert "users: 0" in listed.output
    assert added.exit_code == 0, added.output + str(added.exception)
    assert "created ana (recepcion)" in added.output
