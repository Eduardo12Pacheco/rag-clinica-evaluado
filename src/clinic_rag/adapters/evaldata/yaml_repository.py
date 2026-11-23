"""YAML adapter for the bundled evaluation data (S33, S34, D26, D27)."""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import yaml

from clinic_rag.adapters.evaldata.facts import load_facts_file
from clinic_rag.application.evaluation.calibration import CalibrationItem, build_calibration
from clinic_rag.application.evaluation.dataset import Dataset, build_dataset
from clinic_rag.application.evaluation.gold import Facts
from clinic_rag.application.experiments.spec import ExperimentSpec, build_experiment_spec
from clinic_rag.domain.errors import DatasetError

DEFAULT_SAMPLE_DATA = Path(__file__).resolve().parents[2] / "sample_data"


class YamlDatasetRepository:
    """Read golden, facts, calibration and experiment specs from a data root."""

    def __init__(self, sample_root: Path | None = None) -> None:
        self._root = sample_root or DEFAULT_SAMPLE_DATA

    @property
    def root(self) -> Path:
        """Return the sample-data root used by this repository."""
        return self._root

    def load_golden(self, version: str = "v1") -> Dataset:
        """Load ``golden.<version>.yaml`` and validate its schema."""
        path = self._root / "golden" / f"golden.{version}.yaml"
        if not path.exists():
            raise DatasetError(f"golden dataset does not exist: {path.name}")
        raw, digest = _read_yaml(path)
        if not isinstance(raw, dict):
            raise DatasetError("the golden dataset must be a YAML mapping")
        return build_dataset(raw, sha256=digest)

    def load_facts(self) -> Facts:
        """Load ``facts.yaml``."""
        return load_facts_file(self._root / "facts.yaml")

    def load_calibration(self) -> list[CalibrationItem]:
        """Load ``golden/calibration.v1.yaml``."""
        path = self._root / "golden" / "calibration.v1.yaml"
        raw, _ = _read_yaml(path)
        if not isinstance(raw, dict):
            raise DatasetError("the calibration set must be a YAML mapping")
        return build_calibration(raw)

    def load_experiment_spec(self, name_or_path: str) -> ExperimentSpec:
        """Load a bundled preset name or an explicit YAML experiment spec."""
        candidate = Path(name_or_path)
        path = (
            candidate
            if candidate.is_file()
            else self._root / "experiments" / f"{name_or_path}.yaml"
        )
        if not path.exists():
            raise DatasetError(f"experiment spec does not exist: {name_or_path}")
        raw, _ = _read_yaml(path)
        return build_experiment_spec(raw)


def _read_yaml(path: Path) -> tuple[Any, str]:
    if not path.exists():
        raise DatasetError(f"dataset file does not exist: {path}")
    data = path.read_bytes()
    try:
        raw = yaml.safe_load(data.decode("utf-8"))
    except (UnicodeDecodeError, yaml.YAMLError) as exc:
        raise DatasetError(f"invalid YAML in {path.name}: {exc}") from exc
    return raw, hashlib.sha256(data).hexdigest()


__all__ = ["DEFAULT_SAMPLE_DATA", "YamlDatasetRepository"]
