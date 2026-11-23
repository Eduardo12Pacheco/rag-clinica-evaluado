"""Generated evaluation docs and calibration CLI drift checks (T12)."""

from __future__ import annotations

import json
from pathlib import Path

from typer.testing import CliRunner

from clinic_rag.adapters.cli.main import app
from clinic_rag.adapters.reporting.markdown import write_eval_docs
from clinic_rag.adapters.reporting.store import FileReportStore
from clinic_rag.application.evaluation.calibration import CalibrationResult
from clinic_rag.application.evaluation.report import EvalReport

runner = CliRunner()
ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs" / "EVAL.md"
REPORT = ROOT / "evals" / "results" / "eval.fake.json"
CALIBRATION = ROOT / "evals" / "results" / "calibration.deterministic.json"
REAL = ROOT / "evals" / "results" / "eval.real.json"
REAL_CALIBRATION = ROOT / "evals" / "results" / "calibration.llm.json"
REAL_ABLATION = ROOT / "evals" / "results" / "eval.real.ablation.json"
REAL_QUICK = ROOT / "evals" / "results" / "eval.real.quick.json"


def test_docs_eval_is_generated_from_committed_json() -> None:
    assert REPORT.exists(), "run: clinic-rag eval baseline --write"
    assert CALIBRATION.exists(), "run: clinic-rag eval calibrate"
    evaluation = EvalReport.model_validate(FileReportStore().read(REPORT))
    calibration = CalibrationResult.model_validate(FileReportStore().read(CALIBRATION))

    real = EvalReport.model_validate(FileReportStore().read(REAL)) if REAL.exists() else None
    real_calibration = (
        CalibrationResult.model_validate(FileReportStore().read(REAL_CALIBRATION))
        if real is not None and REAL_CALIBRATION.exists()
        else None
    )
    ablation = (
        EvalReport.model_validate(FileReportStore().read(REAL_ABLATION))
        if real is not None and REAL_ABLATION.exists()
        else None
    )

    quick = (
        EvalReport.model_validate(FileReportStore().read(REAL_QUICK))
        if real is not None and REAL_QUICK.exists()
        else None
    )

    changed, expected = write_eval_docs(
        evaluation,
        calibration,
        DOCS,
        check=True,
        real=real,
        real_calibration=real_calibration,
        real_ablation=ablation,
        real_quick=quick,
    )

    assert changed is False, "docs/EVAL.md is out of date; run: clinic-rag eval docs --write"
    assert expected == DOCS.read_text(encoding="utf-8")
    assert "Calibración del juez" in expected
    assert "n = 134" in expected
    if REAL.exists():
        assert "## Resultados con modelos reales" in expected


def test_eval_docs_check_command_passes() -> None:
    result = runner.invoke(app, ["eval", "docs", "--check"])
    assert result.exit_code == 0, result.stdout + str(result.exception)


def test_calibrate_command_writes_result(tmp_path: Path) -> None:
    out = tmp_path / "calibration.json"
    result = runner.invoke(app, ["--fake", "eval", "calibrate", "--out", str(out)])

    assert result.exit_code == 0, result.stdout + str(result.exception)
    payload = json.loads(out.read_text(encoding="utf-8"))
    calibration = CalibrationResult.model_validate(payload)
    assert calibration.accuracy >= 0.8
    assert calibration.n == 42


def test_docs_check_detects_drift(tmp_path: Path, monkeypatch) -> None:
    # A missing docs file is drift, not a crash.
    monkeypatch.setattr("clinic_rag.adapters.cli.commands.eval.DEFAULT_DOCS", tmp_path / "EVAL.md")
    result = runner.invoke(app, ["eval", "docs", "--check"])
    assert result.exit_code == 4
