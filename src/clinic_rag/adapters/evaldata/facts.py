"""YAML loading of the bundled facts contract (D19, T12)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from clinic_rag.application.evaluation.gold import Facts, build_facts
from clinic_rag.domain.errors import DatasetError


def load_facts_file(path: Path) -> Facts:
    """Read a facts YAML list and return the validated contract."""
    if not path.exists():
        raise DatasetError(f"facts file does not exist: {path}")
    try:
        raw: Any = yaml.safe_load(path.read_text(encoding="utf-8"))
    except yaml.YAMLError as exc:
        raise DatasetError(f"invalid facts YAML in {path.name}: {exc}") from exc
    if not isinstance(raw, list):
        raise DatasetError(f"facts file must contain a YAML list: {path.name}")
    return build_facts(raw)


__all__ = ["load_facts_file"]
