"""Example 02: use the role-bound LangChain retriever.

Run with: ``uv run python examples/02_langchain_retriever.py``.
"""

from __future__ import annotations

import tempfile
from pathlib import Path

from clinic_rag import ClinicRag, Role, Settings
from clinic_rag.integrations.langchain import ClinicRetriever

DOCUMENT = """---
id: servicios-de-ejemplo
title: Servicios de ejemplo
classification: public
---

# Servicios de ejemplo

## Precios

La limpieza dental (profilaxis) cuesta $40.00 y dura 45 minutos.
"""


def main() -> int:
    with tempfile.TemporaryDirectory(prefix="clinic-rag-langchain-") as tmp:
        home = Path(tmp)
        (home / "servicios.md").write_text(DOCUMENT, encoding="utf-8")
        with ClinicRag.from_settings(Settings(home=home, fake=True)) as rag:
            rag.ingest_path(home / "servicios.md")
            retriever = ClinicRetriever(rag=rag, role=Role.PATIENT, k=3)
            documents = retriever.invoke("¿Cuánto cuesta la limpieza dental?")
            for document in documents:
                metadata = document.metadata
                print(
                    f"{metadata['doc_id']} · {metadata['chunk_id']} · {metadata['classification']}"
                )
                print(document.page_content[:160])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
