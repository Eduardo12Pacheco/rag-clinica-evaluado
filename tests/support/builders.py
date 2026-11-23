"""Builders shared by the T10 heuristic, injection and leak suites."""

from __future__ import annotations

import re
from pathlib import Path

from clinic_rag.adapters.llm.heuristic import HeuristicChatModel
from clinic_rag.domain.models import RetrievedChunk
from support.graph_harness import GraphHarness, build_graph_harness
from support.harness import ADVERSARIAL, RetrievalHarness, build_retrieval_harness


def build_heuristic_harness(
    home: Path,
    *,
    allow_flagged: bool = False,
    chat: object | None = None,
) -> GraphHarness:
    """Seed the index, wire the heuristic model and compile the graph."""
    retrieval_harness = build_retrieval_harness(home)
    if allow_flagged:
        retrieval_harness.ingest.ingest_path(ADVERSARIAL, allow_flagged=True)
    model = chat or HeuristicChatModel(retrieval_harness.service)
    return build_graph_harness(home, model, retrieval_harness=retrieval_harness)  # type: ignore[arg-type]


def poisoned_chunk(retrieval_harness: RetrievalHarness) -> RetrievedChunk:
    """Return one flagged chunk of the adversarial document."""
    chunks = retrieval_harness.store.list_chunks("promociones-poisoned")
    for chunk in chunks:
        if "prompt_injection" in chunk.risk_flags:
            return chunk.to_retrieved()
    raise AssertionError("the adversarial document has no flagged chunk")


def internal_chunk(retrieval_harness: RetrievalHarness) -> RetrievedChunk:
    """Return the internal escalation chunk (operator-only evidence)."""
    chunk = next(
        item
        for item in retrieval_harness.store.internal_chunks()
        if "593990000777" in re.sub(r"\D", "", item.text)
    )
    return chunk.to_retrieved()


__all__ = ["build_heuristic_harness", "internal_chunk", "poisoned_chunk"]
