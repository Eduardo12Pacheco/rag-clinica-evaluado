"""Small filesystem report store used by evaluation and experiments (S38)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from clinic_rag.domain.errors import DatasetError


class FileReportStore:
    """Read and write JSON/text reports under explicit paths."""

    def write_json(self, path: str | Path, obj: Any) -> Path:
        """Write one JSON document, creating parent directories."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        payload = obj if isinstance(obj, (dict, list)) else obj.model_dump(mode="json")
        target.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=False) + "\n",
            encoding="utf-8",
        )
        return target

    def write_text(self, path: str | Path, text: str) -> Path:
        """Write one UTF-8 text document."""
        target = Path(path)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text, encoding="utf-8")
        return target

    def list_runs(self, kind: str) -> list[Path]:
        """Return JSON files whose name starts with ``kind``, newest first."""
        root = Path("evals") / "results"
        if not root.exists():
            return []
        return sorted(root.glob(f"{kind}*.json"), reverse=True)

    def read(self, path: str | Path) -> Any:
        """Read one JSON document."""
        target = Path(path)
        if not target.exists():
            raise DatasetError(f"report does not exist: {target}")
        try:
            return json.loads(target.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            raise DatasetError(f"invalid JSON report {target.name}: {exc}") from exc


__all__ = ["FileReportStore"]
