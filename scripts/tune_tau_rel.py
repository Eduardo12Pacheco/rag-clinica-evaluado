"""Tune ``HeuristicConfig.tau_rel`` once against gold relevance (T10, D29).

Retrieval uses the committed default chunker (``markdown_600``) and the fake
embeddings. A retrieved chunk counts as gold-relevant when it contains the
verbatim text of at least one evidence fact of the question. The script reports
precision/recall/F1 for the documented candidate grid; the frozen value is the
one with the highest F1 (ties resolved toward the higher threshold).
"""

from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path
from typing import Any

import yaml

import clinic_rag
from clinic_rag.adapters.llm.heuristic import HeuristicChatModel, HeuristicConfig
from clinic_rag.application.graph.prompts import system_prompt
from clinic_rag.application.graph.schemas import GradeOut
from clinic_rag.application.ports import JsonRequest, LlmTask
from clinic_rag.bootstrap import build_container
from clinic_rag.config import Settings
from clinic_rag.domain.models import Role
from clinic_rag.domain.text import fold

SAMPLE = Path(clinic_rag.__file__).parent / "sample_data"
CANDIDATES = (0.30, 0.35, 0.40, 0.45, 0.50, 0.55, 0.60)


def _facts() -> dict[str, str]:
    payload = yaml.safe_load((SAMPLE / "facts.yaml").read_text(encoding="utf-8"))
    return {row["id"]: str(row["text"]) for row in payload}


def _questions() -> list[dict[str, Any]]:
    payload = yaml.safe_load((SAMPLE / "golden" / "golden.v1.yaml").read_text(encoding="utf-8"))
    return [
        row
        for row in payload["questions"]
        if row.get("exp", "answer") == "answer"
        and row.get("cat") in {"single_hop", "multi_hop", "paraphrase"}
        and row.get("ev")
    ]


def evaluate(
    tau: float, questions: list[dict[str, Any]], facts: dict[str, str], container: Any
) -> dict[str, float]:
    model = HeuristicChatModel(container.retrieval, config=HeuristicConfig(tau_rel=tau))
    tp = fp = fn = 0
    for row in questions:
        result = container.retrieval.search(row["q"], role=Role.PATIENT, k=5)
        chunks = [
            {"index": index, "chunk_id": chunk.chunk_id, "text": chunk.text}
            for index, chunk in enumerate(result.items, start=1)
        ]
        if not chunks:
            continue
        request = JsonRequest(
            task=LlmTask.GRADE,
            system=system_prompt(LlmTask.GRADE),
            user_json={"question": row["q"], "chunks": chunks},
            schema=GradeOut,
        )
        grades = {
            item.chunk_id: item.relevant for item in model.complete_json(request).value.grades
        }
        for chunk in result.items:
            gold = any(fold(facts[fact_id]) in fold(chunk.text) for fact_id in row["ev"])
            predicted = grades.get(chunk.chunk_id, False)
            if gold and predicted:
                tp += 1
            elif predicted:
                fp += 1
            elif gold:
                fn += 1
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {
        "tau_rel": tau,
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true", help="print one JSON document")
    args = parser.parse_args()
    facts = _facts()
    questions = _questions()
    home = Path(tempfile.mkdtemp(prefix="tune-tau-"))
    container = build_container(Settings(home=home, fake=True, chunker="markdown_600"))
    try:
        container.ingest.ingest_path(SAMPLE / "kb")
        container.ingest.ingest_path(SAMPLE / "kb-internal")
        rows = [evaluate(tau, questions, facts, container) for tau in CANDIDATES]
    finally:
        container.close()
    best = max(rows, key=lambda row: (row["f1"], row["tau_rel"]))
    if args.json:
        print(json.dumps({"rows": rows, "best": best}, ensure_ascii=False, indent=2))
        return 0
    print("tau_rel  precision  recall    F1       tp  fp  fn")
    for row in rows:
        print(
            f"{row['tau_rel']:.2f}    {row['precision']:.4f}     {row['recall']:.4f}   "
            f"{row['f1']:.4f}   {row['tp']:3d} {row['fp']:3d} {row['fn']:3d}"
        )
    print(f"\nbest tau_rel={best['tau_rel']:.2f} (F1={best['f1']:.4f})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
