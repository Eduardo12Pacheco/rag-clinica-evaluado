"""Pin the public SDK surface: names and call signatures (S1)."""

from __future__ import annotations

import inspect
import json
import re
from pathlib import Path

import clinic_rag

FIXTURE = Path(__file__).resolve().parent.parent / "fixtures" / "public_api.json"


def _signature(target: object) -> str:
    text = str(inspect.signature(target))  # type: ignore[arg-type]
    # Path defaults render as PosixPath/WindowsPath depending on the runner OS, and
    # annotations as pathlib._local.Path on Python 3.13+.
    text = re.sub(r"\b(?:Posix|Windows)Path\(", "Path(", text)
    return text.replace("pathlib._local.Path", "pathlib.Path")


def public_api_snapshot() -> dict[str, object]:
    """Return the canonical snapshot compared against the committed fixture."""
    exported = sorted(clinic_rag.__all__)
    signatures: dict[str, str] = {}
    for name in exported:
        target = getattr(clinic_rag, name)
        if callable(target):
            signatures[name] = _signature(target)
    return {"all": exported, "signatures": signatures}


def test_public_api_matches_the_committed_snapshot() -> None:
    expected = json.loads(FIXTURE.read_text(encoding="utf-8"))

    assert public_api_snapshot() == expected


def test_public_api_minimum_names() -> None:
    required = {
        "Answer",
        "AnswerStatus",
        "Citation",
        "Classification",
        "ClinicRag",
        "DocumentSummary",
        "IngestReport",
        "RagEvent",
        "RetrievedChunk",
        "Role",
        "Settings",
        "__version__",
    }

    assert required <= set(clinic_rag.__all__)
