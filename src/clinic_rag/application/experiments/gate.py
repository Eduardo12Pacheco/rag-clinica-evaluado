"""Experiment regression gate (S41, D28).

Exit codes follow D32: ``1`` when a configuration's nDCG or recall drops more
than ``max_drop`` below the committed baseline, ``4`` when the dataset hash or
the spec no longer matches the baseline (refresh it explicitly with
``--refresh-baseline`` in the same commit).
"""

from __future__ import annotations

from dataclasses import dataclass, field

from clinic_rag.application.experiments.report import ExperimentResult

MAX_DROP = 0.01
GATED_PREFIXES = ("ndcg@", "recall@")
EXIT_REGRESSION = 1
EXIT_MISMATCH = 4


@dataclass(frozen=True)
class ExperimentGateResult:
    """Outcome of comparing one experiment result with a baseline."""

    ok: bool
    exit_code: int
    failures: list[str] = field(default_factory=list)

    @property
    def message(self) -> str:
        """Return a human-readable one-line summary."""
        return "gate ok" if self.ok else "; ".join(self.failures)


class ExperimentGate:
    """Compare an experiment result with a committed baseline."""

    def __init__(self, max_drop: float = MAX_DROP) -> None:
        if max_drop < 0:
            raise ValueError("max_drop must be non-negative")
        self.max_drop = max_drop

    def check(self, current: ExperimentResult, baseline: ExperimentResult) -> ExperimentGateResult:
        """Return a failure list and the documented exit code."""
        mismatches: list[str] = []
        if current.dataset.sha256 != baseline.dataset.sha256:
            mismatches.append(
                "dataset sha256 differs from the baseline "
                f"({current.dataset.sha256[:12]} != {baseline.dataset.sha256[:12]})"
            )
        if current.spec != baseline.spec:
            mismatches.append("experiment spec differs from the baseline")
        if mismatches:
            return ExperimentGateResult(ok=False, exit_code=EXIT_MISMATCH, failures=mismatches)

        current_runs = {run.id: run for run in current.runs}
        failures: list[str] = []
        for reference in baseline.runs:
            candidate = current_runs.get(reference.id)
            if candidate is None:
                failures.append(f"missing run in the new result: {reference.id}")
                continue
            for name, summary in reference.metrics.items():
                if not name.startswith(GATED_PREFIXES) or name not in candidate.metrics:
                    continue
                actual = candidate.metrics[name].mean
                if actual < summary.mean - self.max_drop:
                    failures.append(
                        f"{reference.id}: {name} dropped to {actual:.4f} from "
                        f"{summary.mean:.4f} (max drop {self.max_drop:g})"
                    )
        if failures:
            return ExperimentGateResult(ok=False, exit_code=EXIT_REGRESSION, failures=failures)
        return ExperimentGateResult(ok=True, exit_code=0)


__all__ = [
    "EXIT_MISMATCH",
    "EXIT_REGRESSION",
    "GATED_PREFIXES",
    "MAX_DROP",
    "ExperimentGate",
    "ExperimentGateResult",
]
