"""OpenAPI snapshot contract (S44, D24, T15)."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from clinic_rag.adapters.cli.commands.api import DEFAULT_SNAPSHOT, render_openapi
from clinic_rag.adapters.cli.main import app

runner = CliRunner()

EXPECTED_PATHS = {
    "/api/v1/health",
    "/api/v1/ready",
    "/api/v1/auth/login",
    "/api/v1/auth/logout",
    "/api/v1/auth/me",
    "/api/v1/query",
    "/api/v1/query/stream",
    "/api/v1/search",
    "/api/v1/documents",
    "/api/v1/documents/{doc_id}",
    "/api/v1/documents/{doc_id}/versions",
    "/api/v1/documents/{doc_id}/chunks",
    "/api/v1/documents/{doc_id}/reingest",
    "/api/v1/documents/{doc_id}/release",
    "/api/v1/documents/scan",
    "/api/v1/chunks/{chunk_id}",
    "/api/v1/experiments",
    "/api/v1/experiments/presets",
    "/api/v1/experiments/{experiment_id}",
    "/api/v1/eval/dataset",
    "/api/v1/eval/runs",
    "/api/v1/eval/runs/{run_id}",
    "/api/v1/jobs/{job_id}",
    "/api/v1/jobs/{job_id}/events",
    "/api/v1/audit",
    "/api/v1/audit/verify",
    "/api/v1/audit/export.csv",
    "/api/v1/traces",
    "/api/v1/traces/{trace_id}",
    "/api/v1/settings",
    "/api/v1/settings/openai-key",
    "/api/v1/settings/test-connection",
    "/api/v1/models/status",
    "/api/v1/models/reranker/pull",
    "/api/v1/index/embed",
    "/api/v1/api-keys",
    "/api/v1/api-keys/{key_id}",
    "/api/v1/graph/mermaid",
    "/api/v1/mcp/snippets",
}


def test_committed_snapshot_matches_the_app() -> None:
    assert Path(DEFAULT_SNAPSHOT).read_text(encoding="utf-8") == render_openapi()


def test_snapshot_contains_every_documented_endpoint() -> None:
    document = json.loads(Path(DEFAULT_SNAPSHOT).read_text(encoding="utf-8"))

    assert document["info"]["version"]
    assert document["openapi"].startswith("3.")
    assert set(document["paths"]) >= EXPECTED_PATHS
    assert "security" not in document.get("components", {})


def test_cli_check_exits_zero_and_detects_drift(tmp_path: Path) -> None:
    ok = runner.invoke(app, ["api", "openapi", "--check"])
    drifted = tmp_path / "openapi.json"
    drifted.write_text("{}\n", encoding="utf-8")
    broken = runner.invoke(app, ["api", "openapi", "--check", "--path", str(drifted)])

    assert ok.exit_code == 0, ok.stdout
    assert "up to date" in ok.stdout
    assert broken.exit_code == 4
