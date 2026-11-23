"""CLI ``search``, ``index`` and ``models`` commands (T8, D32)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from typer.testing import CliRunner

import clinic_rag
from clinic_rag.adapters.cli.main import app

runner = CliRunner()
SAMPLE = Path(clinic_rag.__file__).parent / "sample_data"
KB = SAMPLE / "kb"
INTERNAL = SAMPLE / "kb-internal"


def _invoke(home: Path, *args: str):
    return runner.invoke(app, ["--home", str(home), "--fake", *args])


@pytest.fixture
def seeded_home(tmp_path: Path) -> Path:
    result = _invoke(tmp_path, "ingest", str(KB), str(INTERNAL))
    assert result.exit_code == 0, result.stdout + str(result.exception)
    return tmp_path


def _payload(result: Any) -> dict[str, Any]:
    return json.loads(result.stdout)


def test_search_prints_service_first_and_json_breakdown(seeded_home: Path) -> None:
    result = _invoke(
        seeded_home, "search", "cuánto cuesta una limpieza dental", "--k", "3", "--json"
    )

    assert result.exit_code == 0, result.stdout + str(result.exception)
    payload = _payload(result)
    assert payload["total"] >= 1
    assert payload["items"][0]["doc_id"] == "servicios-y-precios"
    assert payload["items"][0]["scores"]["rrf"] > 0

    table = _invoke(seeded_home, "search", "cuánto cuesta una limpieza dental", "--k", "3")
    assert table.exit_code == 0, table.stdout + str(table.exception)
    assert "servicios-y-precios" in table.stdout


def test_search_role_binding_hides_internal_document(seeded_home: Path) -> None:
    question = "teléfono interno de escalamiento"

    patient = _invoke(seeded_home, "search", question, "--role", "patient", "--json")
    operator = _invoke(seeded_home, "search", question, "--role", "operator", "--json")

    assert patient.exit_code == 0, patient.stdout + str(patient.exception)
    assert operator.exit_code == 0, operator.stdout + str(operator.exception)
    patient_docs = {item["doc_id"] for item in _payload(patient)["items"]}
    operator_docs = {item["doc_id"] for item in _payload(operator)["items"]}
    assert "protocolo-recepcion" not in patient_docs
    assert "protocolo-recepcion" in operator_docs


def test_search_rejects_an_unknown_role(seeded_home: Path) -> None:
    result = _invoke(seeded_home, "search", "limpieza dental", "--role", "admin")

    assert result.exit_code == 2


def test_search_rerank_flag_uses_the_fake_reranker(seeded_home: Path) -> None:
    result = _invoke(seeded_home, "search", "limpieza dental", "--rerank", "--json")

    assert result.exit_code == 0, result.stdout + str(result.exception)
    items = _payload(result)["items"]
    assert items
    assert any(item["scores"]["rerank"] is not None for item in items)


def test_index_status_embed_and_rebuild(seeded_home: Path) -> None:
    status = _invoke(seeded_home, "index", "status", "--json")
    assert status.exit_code == 0, status.stdout + str(status.exception)
    payload = _payload(status)
    assert payload["chunks"] > 0
    assert payload["missing"] == 0
    assert payload["backend"] in {"sqlite-vec", "bruteforce"}

    embed = _invoke(seeded_home, "index", "embed")
    assert embed.exit_code == 0, embed.stdout + str(embed.exception)

    rebuild = _invoke(seeded_home, "index", "rebuild")
    assert rebuild.exit_code == 0, rebuild.stdout + str(rebuild.exception)
    assert "rebuilt" in rebuild.stdout


def test_models_status_reports_download_state(seeded_home: Path) -> None:
    result = _invoke(seeded_home, "models", "status", "--json")

    assert result.exit_code == 0, result.stdout + str(result.exception)
    payload = _payload(result)
    assert payload["downloaded"] is False
    assert payload["variant"] in {"avx2", "arm64"}
