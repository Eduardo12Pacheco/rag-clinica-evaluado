"""``clinic-rag mcp serve --selftest`` and CLI validation (S45, S46, T14)."""

from __future__ import annotations

from pathlib import Path

from typer.testing import CliRunner

from clinic_rag.adapters.cli.main import app

runner = CliRunner()


def test_selftest_lists_the_three_tools_and_exits_zero(tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        ["--fake", "--home", str(tmp_path), "mcp", "serve", "--selftest"],
    )

    assert result.exit_code == 0, result.stdout + str(result.exception)
    assert "ok" in result.stdout
    assert "search_clinic_knowledge" in result.stderr
    assert "answer_clinic_question" in result.stderr
    assert "list_documents" in result.stderr


def test_invalid_role_and_transport_exit_with_usage_error(tmp_path: Path) -> None:
    bad_role = runner.invoke(
        app,
        ["--fake", "--home", str(tmp_path), "mcp", "serve", "--role", "admin", "--selftest"],
    )
    bad_transport = runner.invoke(
        app,
        [
            "--fake",
            "--home",
            str(tmp_path),
            "mcp",
            "serve",
            "--transport",
            "sse",
            "--selftest",
        ],
    )

    assert bad_role.exit_code == 2
    assert bad_transport.exit_code == 2
