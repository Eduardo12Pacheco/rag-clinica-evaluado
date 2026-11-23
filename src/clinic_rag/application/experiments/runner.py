"""Experiment grid runner over ephemeral indexes (S40, D28).

The runner is adapter-free: a runtime factory builds the production container
for each variant home. One ephemeral index is built per (chunking, analyzer,
embedder); every grid cell then reuses it for retrieval-only measurement.
"""

from __future__ import annotations

import platform
import shutil
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Literal, Protocol

from clinic_rag.application.evaluation.dataset import GoldenQuestion
from clinic_rag.application.evaluation.gold import Facts, GoldSet, resolve_gold
from clinic_rag.application.evaluation.report import (
    LatencyResult,
    report_metric_names,
    split_of,
    summarise,
)
from clinic_rag.application.experiments.report import (
    ExperimentEnvironment,
    ExperimentResult,
    ExperimentRun,
    IndexVariant,
    compute_factor_effects,
    dataset_info,
    select_best,
)
from clinic_rag.application.experiments.spec import ExperimentSpec, GridCell, expand_grid
from clinic_rag.application.ports import (
    ChunkRecord,
    ClockPort,
    DatasetRepository,
    DocumentFilters,
    DocumentStore,
    EmbeddingsPort,
    IdGenerator,
)
from clinic_rag.application.services.ingest import IngestService
from clinic_rag.application.services.retrieval import RetrievalService
from clinic_rag.config import Settings
from clinic_rag.domain.errors import DatasetError
from clinic_rag.domain.metrics import (
    context_precision_at_k,
    full_recall_at_k,
    mrr_at_k,
    ndcg_at_k,
    percentile,
    recall_at_k,
)
from clinic_rag.domain.models import Role
from clinic_rag.domain.time import iso_timestamp

DocumentLimit = 200


class ExperimentRuntime(Protocol):
    """The slice of the production container an experiment needs."""

    ingest: IngestService
    retrieval: RetrievalService
    document_store: DocumentStore
    embeddings: EmbeddingsPort
    vector_backend: str

    def close(self) -> None:
        """Release the engine and the checkpointer."""
        ...


RuntimeFactory = Callable[[Settings], ExperimentRuntime]


@dataclass(frozen=True)
class ProgressUpdate:
    """One progress event, reusable by the CLI and the HTTP API (T15)."""

    stage: str
    completed: int
    total: int
    message: str


ProgressCallback = Callable[[ProgressUpdate], None]


class ExperimentRunner:
    """Build one index per variant and evaluate every grid cell."""

    def __init__(  # noqa: PLR0913 - explicit collaborators
        self,
        *,
        runtime_factory: RuntimeFactory,
        dataset_repository: DatasetRepository,
        corpus_root: Path,
        settings: Settings,
        clock: ClockPort,
        ids: IdGenerator,
    ) -> None:
        self._runtime_factory = runtime_factory
        self._datasets = dataset_repository
        self._corpus_root = corpus_root
        self._settings = settings
        self._clock = clock
        self._ids = ids

    def run(
        self,
        spec: ExperimentSpec,
        *,
        profile: Literal["fake", "real"] = "fake",
        progress_cb: ProgressCallback | None = None,
    ) -> ExperimentResult:
        """Evaluate the grid and return the complete experiment result."""
        version = spec.dataset.split(".", 1)[1]
        dataset = self._datasets.load_golden(version)
        questions = dataset.select(categories=spec.categories)
        if not questions:
            raise DatasetError("the experiment selection is empty")
        facts = self._datasets.load_facts()
        cells = expand_grid(spec)
        grouped = _group_cells(cells)
        total = len(grouped) + len(cells)
        completed = 0
        runs: list[ExperimentRun] = []
        variants: list[IndexVariant] = []
        backend = "unknown"
        for chunking, analyzer in grouped:
            home = Path(tempfile.mkdtemp(prefix="clinic-rag-experiment-"))
            runtime: ExperimentRuntime | None = None
            try:
                _share_reranker(self._settings.data_dir, home, spec=spec)
                runtime = self._runtime_factory(
                    self._variant_settings(spec, chunking=chunking, analyzer=analyzer, home=home)
                )
                backend = runtime.vector_backend
                variant, gold = self._build_index(
                    runtime,
                    spec,
                    questions,
                    facts,
                    chunking=chunking,
                    analyzer=analyzer,
                )
                variants.append(variant)
                completed += 1
                _progress(
                    progress_cb,
                    "index",
                    completed,
                    total,
                    f"indexed {chunking}/{analyzer} ({variant.n_chunks} chunks)",
                )
                for cell in grouped[(chunking, analyzer)]:
                    runs.append(self._evaluate_cell(runtime, cell, questions, gold))
                    completed += 1
                    _progress(
                        progress_cb,
                        "retrieval",
                        completed,
                        total,
                        f"evaluated {cell.id}",
                    )
            finally:
                if runtime is not None:
                    runtime.close()
                shutil.rmtree(home, ignore_errors=True)
        best = select_best(
            runs,
            reference_k=spec.reference_k,
            metric=spec.selection_metric,
            split="dev" if profile == "real" else None,
        )
        return ExperimentResult(
            run_id=self._ids.new_run_id(),
            ts=iso_timestamp(self._clock.now()),
            profile=profile,
            spec=spec,
            environment=ExperimentEnvironment(
                profile=profile,
                python=platform.python_version(),
                platform=f"{platform.system()} {platform.machine()}".strip(),
                created_at=iso_timestamp(self._clock.now()),
                embeddings=spec.models.embeddings,
                reranker=spec.models.reranker,
                vector_backend=backend,
            ),
            dataset=dataset_info(dataset),
            index_variants=variants,
            runs=runs,
            best=best,
            factor_effects=compute_factor_effects(runs, reference_k=spec.reference_k),
        )

    # --------------------------------------------------------------- internals
    def _variant_settings(
        self,
        spec: ExperimentSpec,
        *,
        chunking: str,
        analyzer: str,
        home: Path,
    ) -> Settings:
        forced_fake = self._settings.fake
        embedding_provider = "fake" if forced_fake else spec.models.embeddings
        rerank_provider = "fake" if forced_fake else spec.models.reranker
        return self._settings.model_copy(
            update={
                "home": home,
                "chunker": chunking,
                "analyzer": analyzer,
                "embedding_provider": embedding_provider,
                "rerank_provider": rerank_provider,
            }
        )

    def _build_index(  # noqa: PLR0913 - explicit variant inputs
        self,
        runtime: ExperimentRuntime,
        spec: ExperimentSpec,
        questions: Sequence[GoldenQuestion],
        facts: Facts,
        *,
        chunking: str,
        analyzer: str,
    ) -> tuple[IndexVariant, dict[str, GoldSet]]:
        for name in spec.corpus:
            path = self._corpus_root / name
            if not path.exists():
                raise DatasetError(f"corpus directory does not exist: {path}")
            runtime.ingest.ingest_path(path, allow_flagged=name == "adversarial")
        runtime.retrieval.ensure_embeddings()
        canonical: dict[str, str] = {}
        chunks_by_doc: dict[str, list[ChunkRecord]] = {}
        for summary in runtime.document_store.list_documents(
            DocumentFilters(role=Role.OPERATOR, limit=DocumentLimit)
        ):
            version = runtime.document_store.current_version(summary.id)
            if version is None:
                continue
            canonical[summary.id] = version.canonical_text
            chunks_by_doc[summary.id] = list(runtime.document_store.list_chunks(summary.id))
        gold = {
            question.id: resolve_gold(
                question,
                facts=facts,
                canonical_texts=canonical,
                chunks_by_doc=chunks_by_doc,
            )
            for question in questions
            if question.evidence
        }
        return (
            IndexVariant(
                chunking=chunking,
                analyzer=analyzer,
                embedder=runtime.embeddings.profile.provider,
                profile=runtime.embeddings.profile.id,
                n_documents=len(canonical),
                n_chunks=sum(len(chunks) for chunks in chunks_by_doc.values()),
            ),
            gold,
        )

    def _evaluate_cell(
        self,
        runtime: ExperimentRuntime,
        cell: GridCell,
        questions: Sequence[GoldenQuestion],
        gold: dict[str, GoldSet],
    ) -> ExperimentRun:
        values: dict[str, list[float]] = {}
        per_category: dict[str, dict[str, list[float]]] = {}
        split_values: dict[str, dict[str, list[float]]] = {"dev": {}, "test": {}}
        latencies: list[float] = []
        for question in questions:
            result = runtime.retrieval.search(
                question.question,
                role=Role.PATIENT,
                k=cell.k,
                mode=cell.retrieval,
                rerank=cell.rerank,
            )
            latencies.append(result.latency_ms)
            resolved = gold.get(question.id)
            units = resolved.unit_sets if resolved is not None else []
            metrics = _retrieval_values(units, [item.chunk_id for item in result.items], cell.k)
            if not metrics:
                continue
            split = split_of(question.id, question.category)
            for name, value in metrics.items():
                values.setdefault(name, []).append(value)
                split_values[split].setdefault(name, []).append(value)
                category = per_category.setdefault(question.category, {})
                category.setdefault(name, []).append(value)
        return ExperimentRun(
            id=cell.id,
            chunking=cell.chunking,
            analyzer=cell.analyzer,
            retrieval=cell.retrieval,
            rerank=cell.rerank,
            k=cell.k,
            questions=len(values.get(f"ndcg@{cell.k}", [])),
            metrics={name: summarise(items) for name, items in values.items()},
            per_category={
                category: {name: summarise(items) for name, items in metrics.items()}
                for category, metrics in per_category.items()
            },
            split_metrics={
                split: {name: summarise(items) for name, items in metrics.items()}
                for split, metrics in split_values.items()
            },
            latency_ms=LatencyResult(
                p50=round(percentile(latencies, 50), 3),
                p95=round(percentile(latencies, 95), 3),
            ),
        )


def _share_reranker(
    base_home: Path,
    variant_home: Path,
    *,
    spec: ExperimentSpec,
) -> None:
    """Copy a downloaded ONNX reranker into an ephemeral variant home (T20).

    The experiment builds one throwaway data directory per index variant, while
    the reranker files are downloaded once by ``clinic-rag models pull`` into the
    user's data directory. Copying them avoids re-downloading ~136 MB per variant.
    """
    if spec.models.reranker != "onnx":
        return
    source = base_home / "models" / "reranker"
    if not source.is_dir():
        raise DatasetError(
            "the ONNX reranker is not downloaded; run: clinic-rag models pull reranker"
        )
    target = variant_home / "models" / "reranker"
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(source, target, dirs_exist_ok=True)


def _group_cells(cells: Sequence[GridCell]) -> dict[tuple[str, str], list[GridCell]]:
    grouped: dict[tuple[str, str], list[GridCell]] = {}
    for cell in cells:
        grouped.setdefault(cell.index_key, []).append(cell)
    return grouped


def _retrieval_values(units: Sequence[set[str]], ranked: Sequence[str], k: int) -> dict[str, float]:
    if not units:
        return {}
    names = report_metric_names(k)
    return {
        names["recall"]: recall_at_k(list(units), list(ranked), k),
        names["full_recall"]: full_recall_at_k(list(units), list(ranked), k),
        names["mrr@10"]: mrr_at_k(list(units), list(ranked), 10),
        names["ndcg"]: ndcg_at_k(list(units), list(ranked), k),
        names["context_precision"]: context_precision_at_k(list(units), list(ranked), k),
    }


def _progress(
    callback: ProgressCallback | None,
    stage: str,
    completed: int,
    total: int,
    message: str,
) -> None:
    if callback is not None:
        callback(ProgressUpdate(stage=stage, completed=completed, total=total, message=message))


__all__ = [
    "ExperimentRunner",
    "ExperimentRuntime",
    "ProgressCallback",
    "ProgressUpdate",
    "RuntimeFactory",
]
