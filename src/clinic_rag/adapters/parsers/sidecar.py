"""YAML sidecar metadata reader for non-Markdown sources (S6, D19)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

from clinic_rag.domain.documents import validate_classification
from clinic_rag.domain.errors import ConfigError

SIDECAR_SUFFIX = ".meta.yaml"


class YamlSidecarReader:
    """Read ``<name>.meta.yaml`` next to a source file."""

    def load(self, path: Path) -> dict[str, Any]:
        """Return the supported sidecar fields; an absent sidecar yields ``{}``."""
        sidecar = path.with_suffix(SIDECAR_SUFFIX)
        if not sidecar.is_file():
            return {}
        try:
            loaded = yaml.safe_load(sidecar.read_text(encoding="utf-8")) or {}
        except (OSError, yaml.YAMLError) as exc:
            raise ConfigError(f"{sidecar.name}: invalid sidecar metadata: {exc}") from exc
        if not isinstance(loaded, dict):
            raise ConfigError(f"{sidecar.name}: sidecar metadata must be a mapping")
        result: dict[str, Any] = {}
        for key in ("id", "title", "classification"):
            value = loaded.get(key)
            if value is not None:
                result[key] = value
        if "classification" in result:
            validate_classification(result["classification"])
        return result


__all__ = ["SIDECAR_SUFFIX", "YamlSidecarReader"]
