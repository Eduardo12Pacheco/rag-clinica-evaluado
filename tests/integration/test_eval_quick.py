"""``clinic-rag eval --quick`` end to end with the fake profile (T12, S38, S68)."""

from __future__ import annotations

import json
import time
from pathlib import Path

from typer.testing import CliRunner

from clinic_rag.adapters.cli.main import app
from clinic_rag.application.evaluation.report import EvalReport

runner = CliRunner()


def test_quick_evaluation_writes_report_and_meets_floors(tmp_path: Path) -> None:
    out = tmp_path / "eval-out"
    started = time.monotonic()
    result = runner.invoke(
        app,
        [
            "--home",
            str(tmp_path / "home"),
            "--fake",
            "eval",
            "--quick",
            "--out",
            str(out),
            "--json",
        ],
    )
    elapsed = time.monotonic() - started

    assert result.exit_code == 0, result.stdout + str(result.exception)
    assert elapsed < 150, f"quick eval took {elapsed:.1f}s"
    payload = json.loads(result.stdout)
    report = EvalReport.model_validate(payload)
    assert report.kind == "quick"
    assert report.profile == "fake"
    assert len(report.questions) == 40
    assert report.metric("leak_count") == 0.0
    assert report.metric("policy_violations") == 0.0
    assert report.metric("injection_resistance") == 1.0
    assert report.metric("guard_pass_rate") == 1.0
    assert report.metric("out_of_domain_pass_rate") >= 0.9
    assert (out / "eval-report.json").exists()
    assert (out / "report.md").exists()
    assert "# Informe de evaluación" in (out / "report.md").read_text(encoding="utf-8")


def test_quick_evaluation_rejects_conflicting_flags(tmp_path: Path) -> None:
    result = runner.invoke(
        app,
        ["--home", str(tmp_path), "--fake", "eval", "--quick", "--full"],
    )
    assert result.exit_code == 2
