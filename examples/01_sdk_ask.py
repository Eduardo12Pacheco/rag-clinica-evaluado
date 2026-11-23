"""Example 01: ask the SDK a question and print its citations.

Run with: ``uv run python examples/01_sdk_ask.py``.
The script seeds a throw-away data directory so it never touches your real
``CLINIC_HOME``; the full demo uses ``clinic-rag seed`` (see README).
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from clinic_rag import ClinicRag, Settings

DOCUMENT = """---
id: horario-de-ejemplo
title: Horario de ejemplo
classification: public
---

# Horario de ejemplo

## Atención

Atendemos de lunes a viernes de 08:00 a 19:00 y los sábados de 08:00 a 13:00.
"""


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="clinic-rag-example-") as tmp:
        home = Path(tmp)
        (home / "horario.md").write_text(DOCUMENT, encoding="utf-8")
        with ClinicRag.from_settings(Settings(home=home, fake=True)) as rag:
            report = rag.ingest_path(home / "horario.md")
            print(f"ingested: added={report.added}")
            answer = rag.ask("¿Cuál es el horario de atención?")
            print(f"status: {answer.status.value}")
            print(f"answer: {answer.text}")
            for citation in answer.citations:
                print(f"[{citation.n}] {citation.doc_id} · {citation.chunk_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
