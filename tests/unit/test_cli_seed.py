"""CLI ``seed`` acceptance (T11, D32)."""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from typer.testing import CliRunner

from clinic_rag.adapters.cli.main import app

runner = CliRunner()


def _invoke(home: Path, *args: str):
    return runner.invoke(app, ["--home", str(home), "--fake", *args])


def test_seed_loads_16_documents_and_prints_counts(tmp_path: Path) -> None:
    result = _invoke(tmp_path, "seed", "--demo-users")

    assert result.exit_code == 0, result.stdout + str(result.exception)
    assert "documents: 16" in result.stdout
    assert "chunks: 86" in result.stdout
    assert "embedded: 86" in result.stdout
    for username in ("recepcion", "clinician", "admin"):
        assert username in result.stdout


def test_seed_is_idempotent_and_never_ingests_the_poisoned_document(tmp_path: Path) -> None:
    first = _invoke(tmp_path, "seed")
    second = _invoke(tmp_path, "seed")
    documents = _invoke(tmp_path, "docs", "list", "--json")

    assert first.exit_code == 0, first.stdout + str(first.exception)
    assert second.exit_code == 0, second.stdout + str(second.exception)
    assert "unchanged 16" in second.stdout
    assert "quarantined 0" in second.stdout
    assert "promociones-poisoned" not in documents.stdout


def test_seed_no_embed_still_reports_embedded_chunks(tmp_path: Path) -> None:
    result = _invoke(tmp_path, "seed", "--no-embed")

    assert result.exit_code == 0, result.stdout + str(result.exception)
    assert "embedded: 86" in result.stdout


def test_seed_spreads_document_ingestion_times(tmp_path: Path) -> None:
    first = _invoke(tmp_path, "seed")
    second = _invoke(tmp_path, "seed")
    documents = json.loads(_invoke(tmp_path, "docs", "list", "--json").stdout)

    assert first.exit_code == 0, first.stdout + str(first.exception)
    assert second.exit_code == 0, second.stdout + str(second.exception)
    stamps = [datetime.fromisoformat(item["updated"]) for item in documents["items"]]
    minutes = {stamp.strftime("%Y-%m-%dT%H:%M") for stamp in stamps}
    assert len(minutes) == len(stamps), stamps
    ordered = sorted(stamps)
    assert ordered[-1] > ordered[0]
