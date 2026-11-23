"""Experiment spec schema, validation and grid expansion (S40, D28)."""

from __future__ import annotations

import pytest

from clinic_rag.adapters.evaldata.yaml_repository import YamlDatasetRepository
from clinic_rag.application.experiments.spec import (
    ExperimentModels,
    ExperimentSpec,
    build_experiment_spec,
    expand_grid,
)
from clinic_rag.domain.errors import DatasetError


def _raw(**overrides: object) -> dict[str, object]:
    raw: dict[str, object] = {
        "schema": "clinic_rag.experiment-spec/v1",
        "name": "test",
        "dataset": "golden.v1",
        "categories": ["single_hop", "multi_hop"],
        "corpus": ["kb", "kb-internal", "adversarial"],
        "models": {"embeddings": "fake", "reranker": "fake"},
        "selection_metric": "ndcg",
        "reference_k": 5,
        "grid": {
            "chunking": ["fixed_400_80", "markdown_600"],
            "analyzer": ["fold_stem"],
            "retrieval": ["bm25", "hybrid"],
            "rerank": [False, True],
            "k": [3, 5],
        },
    }
    raw.update(overrides)
    return raw


def test_bundled_presets_expand_to_the_documented_grids() -> None:
    repo = YamlDatasetRepository()
    default = repo.load_experiment_spec("default")
    assert isinstance(default, ExperimentSpec)
    assert len(expand_grid(default)) == 72
    analyzer = repo.load_experiment_spec("analyzer")
    assert len(expand_grid(analyzer)) == 12
    quick = repo.load_experiment_spec("quick")
    assert len(expand_grid(quick)) == 4
    assert {cell.chunking for cell in expand_grid(quick)} == {"fixed_400_80", "markdown_600"}


def test_grid_expansion_is_stable_and_uses_the_documented_run_id() -> None:
    spec = build_experiment_spec(_raw())
    cells = expand_grid(spec)
    assert [cell.id for cell in cells][:3] == [
        "fixed_400_80|fold_stem|bm25|rerank=0|k=3",
        "fixed_400_80|fold_stem|bm25|rerank=0|k=5",
        "fixed_400_80|fold_stem|bm25|rerank=1|k=3",
    ]
    assert len(cells) == 16
    assert expand_grid(spec) == cells
    assert cells[-1].id == "markdown_600|fold_stem|hybrid|rerank=1|k=5"


def test_spec_defaults_and_model_profiles() -> None:
    spec = build_experiment_spec(_raw())
    assert spec.dataset == "golden.v1"
    assert spec.corpus == ("kb", "kb-internal", "adversarial")
    assert spec.models == ExperimentModels(embeddings="fake", reranker="fake")
    assert spec.reference_k == 5
    assert spec.selection_metric == "ndcg"


@pytest.mark.parametrize(
    "overrides",
    [
        {"schema": "clinic_rag.experiment-spec/v2"},
        {"name": ""},
        {"dataset": "golden"},
        {"categories": ["not_a_category"]},
        {"corpus": []},
        {"reference_k": 7},
        {"selection_metric": "recall"},
        {
            "models": {"embeddings": "fake", "reranker": "none"},
            "grid": {
                "chunking": ["markdown_600"],
                "analyzer": ["fold_stem"],
                "retrieval": ["hybrid"],
                "rerank": [True],
                "k": [5],
            },
        },
        {
            "grid": {
                "chunking": ["unknown_400"],
                "analyzer": ["fold_stem"],
                "retrieval": ["hybrid"],
                "rerank": [False],
                "k": [5],
            }
        },
        {
            "grid": {
                "chunking": ["markdown_600"],
                "analyzer": ["fold_stem"],
                "retrieval": ["hybrid"],
                "rerank": [False],
                "k": [0],
            }
        },
        {
            "grid": {
                "chunking": ["markdown_600"],
                "analyzer": ["fold_stem"],
                "retrieval": ["fuzzy"],
                "rerank": [False],
                "k": [5],
            }
        },
        {
            "grid": {
                "chunking": ["markdown_600"],
                "analyzer": ["stem_only"],
                "retrieval": ["hybrid"],
                "rerank": [False],
                "k": [5],
            }
        },
        {
            "grid": {
                "chunking": [],
                "analyzer": ["fold_stem"],
                "retrieval": ["hybrid"],
                "rerank": [False],
                "k": [5],
            }
        },
    ],
)
def test_invalid_specs_are_rejected(overrides: dict[str, object]) -> None:
    with pytest.raises(DatasetError):
        build_experiment_spec(_raw(**overrides))


def test_missing_required_sections_are_rejected() -> None:
    with pytest.raises(DatasetError):
        build_experiment_spec({"schema": "clinic_rag.experiment-spec/v1"})
    with pytest.raises(DatasetError):
        build_experiment_spec(["not", "a", "mapping"])
