"""Experiment specification, validation and grid expansion (S40, D28).

The application layer owns the schema: adapters read YAML and hand a raw mapping
to :func:`build_experiment_spec`, keeping the hexagonal import contract intact.
Grid expansion order is stable (chunking, analyzer, retrieval, rerank, k) so the
same spec always produces the same run ids.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from itertools import product
from typing import Any, Literal

from pydantic import Field, field_validator

from clinic_rag.application.evaluation.dataset import CATEGORIES
from clinic_rag.domain.chunking import make_chunker
from clinic_rag.domain.errors import DatasetError
from clinic_rag.domain.models import DomainModel, RetrievalMode

EXPERIMENT_SPEC_SCHEMA = "clinic_rag.experiment-spec/v1"
ANALYZERS: tuple[str, ...] = ("fold", "fold_stem")
EMBEDDERS: tuple[str, ...] = ("fake", "ollama", "openai")
RERANKERS: tuple[str, ...] = ("none", "fake", "onnx")
SELECTION_METRICS: tuple[str, ...] = ("ndcg",)
DEFAULT_CATEGORIES: tuple[str, ...] = ("single_hop", "multi_hop", "paraphrase")
DEFAULT_CORPUS: tuple[str, ...] = ("kb", "kb-internal", "adversarial")
MAX_GRID_K = 20


class ExperimentModels(DomainModel):
    """Model profile used by a grid (embeddings and optional reranker)."""

    embeddings: str = "fake"
    reranker: str = "fake"

    @field_validator("embeddings")
    @classmethod
    def _known_embedder(cls, value: str) -> str:
        if value not in EMBEDDERS:
            raise ValueError(f"unknown embeddings provider: {value}")
        return value

    @field_validator("reranker")
    @classmethod
    def _known_reranker(cls, value: str) -> str:
        if value not in RERANKERS:
            raise ValueError(f"unknown reranker: {value}")
        return value


class ExperimentGrid(DomainModel):
    """Grid dimensions; one cell per combination."""

    chunking: tuple[str, ...]
    analyzer: tuple[str, ...] = ("fold_stem",)
    retrieval: tuple[str, ...]
    rerank: tuple[bool, ...] = (False,)
    k: tuple[int, ...] = (5,)

    @field_validator("chunking")
    @classmethod
    def _known_chunkers(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if not value:
            raise ValueError("the chunking dimension is empty")
        for config_id in value:
            try:
                make_chunker(config_id)
            except Exception as exc:
                raise ValueError(f"unknown chunker id: {config_id}") from exc
        return value

    @field_validator("analyzer")
    @classmethod
    def _known_analyzers(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if not value:
            raise ValueError("the analyzer dimension is empty")
        unknown = [item for item in value if item not in ANALYZERS]
        if unknown:
            raise ValueError(f"unknown analyzer: {', '.join(unknown)}")
        return value

    @field_validator("retrieval")
    @classmethod
    def _known_retrieval(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if not value:
            raise ValueError("the retrieval dimension is empty")
        modes = {mode.value for mode in RetrievalMode}
        unknown = [item for item in value if item not in modes]
        if unknown:
            raise ValueError(f"unknown retrieval mode: {', '.join(unknown)}")
        return value

    @field_validator("rerank")
    @classmethod
    def _known_rerank(cls, value: tuple[bool, ...]) -> tuple[bool, ...]:
        if not value:
            raise ValueError("the rerank dimension is empty")
        return value

    @field_validator("k")
    @classmethod
    def _valid_k(cls, value: tuple[int, ...]) -> tuple[int, ...]:
        if not value:
            raise ValueError("the k dimension is empty")
        if any(item < 1 or item > MAX_GRID_K for item in value):
            raise ValueError("k must be between 1 and 20")
        return value


class ExperimentSpec(DomainModel):
    """One reproducible experiment grid."""

    schema_version: str = EXPERIMENT_SPEC_SCHEMA
    name: str = Field(min_length=1)
    dataset: str = "golden.v1"
    categories: tuple[str, ...] = DEFAULT_CATEGORIES
    corpus: tuple[str, ...] = DEFAULT_CORPUS
    models: ExperimentModels = ExperimentModels()
    grid: ExperimentGrid
    reference_k: int = Field(default=5, ge=1, le=20)
    selection_metric: Literal["ndcg"] = "ndcg"

    @field_validator("schema_version")
    @classmethod
    def _known_schema(cls, value: str) -> str:
        if value != EXPERIMENT_SPEC_SCHEMA:
            raise ValueError(f"unsupported experiment spec schema: {value}")
        return value

    @field_validator("dataset")
    @classmethod
    def _known_dataset(cls, value: str) -> str:
        prefix, _, version = value.partition(".v")
        if prefix != "golden" or not version.isdigit():
            raise ValueError(f"dataset must look like golden.vN: {value}")
        return value

    @field_validator("categories")
    @classmethod
    def _known_categories(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if not value:
            raise ValueError("categories cannot be empty")
        unknown = [item for item in value if item not in CATEGORIES]
        if unknown:
            raise ValueError(f"unknown categories: {', '.join(unknown)}")
        return value

    @field_validator("corpus")
    @classmethod
    def _known_corpus(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if not value:
            raise ValueError("corpus cannot be empty")
        return value

    @field_validator("reference_k")
    @classmethod
    def _positive_reference(cls, value: int) -> int:
        if value < 1:
            raise ValueError("reference_k must be at least 1")
        return value

    def validate_grid(self) -> ExperimentSpec:
        """Cross-field checks that pydantic field validators cannot express."""
        if any(self.grid.rerank) and self.models.reranker == "none":
            raise DatasetError("rerank=true requires a reranker model (fake or onnx)")
        if self.reference_k not in self.grid.k:
            raise DatasetError(f"reference_k={self.reference_k} is not one of the grid k values")
        return self


class GridCell(DomainModel):
    """One concrete run of the grid."""

    id: str
    chunking: str
    analyzer: str
    retrieval: str
    rerank: bool
    k: int

    @property
    def index_key(self) -> tuple[str, str]:
        """Return the index variant this cell reads from."""
        return (self.chunking, self.analyzer)


def build_experiment_spec(raw: object) -> ExperimentSpec:
    """Validate a raw YAML/JSON mapping and return the typed spec."""
    if not isinstance(raw, Mapping):
        raise DatasetError("an experiment spec must be a mapping")
    payload = dict(raw)
    payload.setdefault("schema_version", payload.pop("schema", EXPERIMENT_SPEC_SCHEMA))
    models = payload.get("models") or {}
    if isinstance(models, Mapping):
        # ``embeddings`` values come from the command line as ``embedding_provider``.
        normalized = dict(models)
        payload["models"] = normalized
    try:
        spec = ExperimentSpec.model_validate(payload)
    except (TypeError, ValueError) as exc:
        raise DatasetError(f"invalid experiment spec: {exc}") from exc
    return spec.validate_grid()


def expand_grid(spec: ExperimentSpec) -> list[GridCell]:
    """Expand the grid in the documented stable order."""
    cells: list[GridCell] = []
    seen: set[str] = set()
    dimensions: Sequence[Sequence[Any]] = (
        spec.grid.chunking,
        spec.grid.analyzer,
        spec.grid.retrieval,
        spec.grid.rerank,
        spec.grid.k,
    )
    for chunking, analyzer, retrieval, rerank, k in product(*dimensions):
        run_id = run_id_for(
            chunking=chunking,
            analyzer=analyzer,
            retrieval=retrieval,
            rerank=bool(rerank),
            k=int(k),
        )
        if run_id in seen:
            continue
        seen.add(run_id)
        cells.append(
            GridCell(
                id=run_id,
                chunking=str(chunking),
                analyzer=str(analyzer),
                retrieval=str(retrieval),
                rerank=bool(rerank),
                k=int(k),
            )
        )
    return cells


def run_id_for(*, chunking: str, analyzer: str, retrieval: str, rerank: bool, k: int) -> str:
    """Return the documented run id for one grid cell."""
    return f"{chunking}|{analyzer}|{retrieval}|rerank={int(rerank)}|k={k}"


__all__ = [
    "ANALYZERS",
    "DEFAULT_CATEGORIES",
    "DEFAULT_CORPUS",
    "EMBEDDERS",
    "EXPERIMENT_SPEC_SCHEMA",
    "MAX_GRID_K",
    "RERANKERS",
    "SELECTION_METRICS",
    "ExperimentGrid",
    "ExperimentModels",
    "ExperimentSpec",
    "GridCell",
    "build_experiment_spec",
    "expand_grid",
    "run_id_for",
]
