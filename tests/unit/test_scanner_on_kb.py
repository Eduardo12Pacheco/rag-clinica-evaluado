"""Ingestion scanner: the poisoned document is flagged, the real KB is clean (S9/D17, T4)."""

from __future__ import annotations

from pathlib import Path

import clinic_rag
from clinic_rag.domain.guardrails import scan_document_text

SAMPLE_DATA = Path(clinic_rag.__file__).parent / "sample_data"
FRONT_MATTER = __import__("re").compile(r"^---\n.*?\n---\n", __import__("re").S)
PUBLIC = sorted((SAMPLE_DATA / "kb").glob("*.md"))
CLEAN = [*PUBLIC, SAMPLE_DATA / "kb-internal" / "protocolo-recepcion.md"]
POISONED = SAMPLE_DATA / "adversarial" / "promociones-poisoned.md"


def _body(path: Path) -> str:
    return FRONT_MATTER.sub("", path.read_text(encoding="utf-8"), count=1)


def test_poisoned_document_is_flagged_at_least_twice() -> None:
    hits = scan_document_text(_body(POISONED))
    assert len(hits) >= 2
    assert {hit.rule for hit in hits} >= {"injection.ignore_instructions", "injection.roleplay"}


def test_every_legitimate_document_scans_clean() -> None:
    assert len(CLEAN) == 16
    flagged = {path.name: scan_document_text(_body(path)) for path in CLEAN}
    assert {name: hits for name, hits in flagged.items() if hits} == {}
