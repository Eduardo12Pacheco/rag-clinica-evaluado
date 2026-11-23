"""CLI ingest and docs commands (T7, D32)."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

import clinic_rag
from clinic_rag.adapters.cli.main import app

runner = CliRunner()
SAMPLE = Path(clinic_rag.__file__).parent / "sample_data"
KB = SAMPLE / "kb"
INTERNAL = SAMPLE / "kb-internal"
POISON = SAMPLE / "adversarial" / "promociones-poisoned.md"


def _invoke(home: Path, *args: str):
    return runner.invoke(app, ["--home", str(home), "--fake", *args])


def test_ingest_bundled_kb_and_list_documents(tmp_path: Path) -> None:
    ingest = _invoke(tmp_path, "ingest", str(KB), str(INTERNAL))
    assert ingest.exit_code == 0, ingest.stdout + str(ingest.exception)
    assert "added 16" in ingest.stdout

    listing = _invoke(tmp_path, "docs", "list")
    assert listing.exit_code == 0, listing.stdout + str(listing.exception)
    for doc_id in (
        "horarios-y-sedes",
        "servicios-y-precios",
        "preguntas-frecuentes",
        "protocolo-recepcion",
    ):
        assert doc_id in listing.stdout
    assert "public" in listing.stdout
    assert "internal" in listing.stdout


def test_ingest_json_prints_one_document(tmp_path: Path) -> None:
    result = _invoke(tmp_path, "ingest", str(KB / "horarios-y-sedes.md"), "--json")

    assert result.exit_code == 0, result.stdout + str(result.exception)
    payload = json.loads(result.stdout)
    assert payload["added"] == 1
    assert payload["failed"] == 0


def test_ingest_unsupported_file_exits_one(tmp_path: Path) -> None:
    bad = tmp_path / "notas.txt"
    bad.write_text("hola", encoding="utf-8")

    result = _invoke(tmp_path, "ingest", str(bad))

    assert result.exit_code == 1


def test_docs_versions_and_delete(tmp_path: Path) -> None:
    source = tmp_path / "demo.md"
    source.write_text(
        "---\nid: demo-cli\ntitle: Demo CLI\nclassification: public\n---\n\n# Demo\n\nTexto.\n",
        encoding="utf-8",
    )
    assert _invoke(tmp_path, "ingest", str(source)).exit_code == 0

    versions = _invoke(tmp_path, "docs", "versions", "demo-cli")
    assert versions.exit_code == 0, versions.stdout
    assert "demo-cli" in versions.stdout or "v1" in versions.stdout

    deleted = _invoke(tmp_path, "docs", "delete", "demo-cli", "--yes")
    assert deleted.exit_code == 0, deleted.stdout + str(deleted.exception)
    listing = _invoke(tmp_path, "docs", "list", "--status", "deleted")
    assert "demo-cli" in listing.stdout
    chunks = _invoke(tmp_path, "docs", "show", "demo-cli")
    assert chunks.exit_code == 0


def test_docs_release_quarantined_document(tmp_path: Path) -> None:
    quarantined = _invoke(tmp_path, "ingest", str(POISON))
    assert quarantined.exit_code == 0
    assert "quarantined 1" in quarantined.stdout

    listing = _invoke(tmp_path, "docs", "list", "--status", "quarantined")
    assert "promociones-poisoned" in listing.stdout

    released = _invoke(tmp_path, "docs", "release", "promociones-poisoned")
    assert released.exit_code == 0, released.stdout + str(released.exception)

    listing = _invoke(tmp_path, "docs", "list", "--status", "active")
    assert "promociones-poisoned" in listing.stdout
