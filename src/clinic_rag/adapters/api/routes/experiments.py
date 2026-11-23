"""Experiment runs, presets and results endpoints (S40, S50, T15)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import yaml
from fastapi import APIRouter, HTTPException, status
from sqlalchemy import insert, select, update

from clinic_rag.adapters.api.deps import AdminDep, OperatorDep, Services
from clinic_rag.adapters.api.jobs import FixedIds
from clinic_rag.adapters.api.schemas import ExperimentRunRequest
from clinic_rag.adapters.evaldata.yaml_repository import YamlDatasetRepository
from clinic_rag.adapters.reporting.experiment import render_experiment_assets
from clinic_rag.adapters.reporting.store import FileReportStore
from clinic_rag.adapters.storage.clock import SystemClock
from clinic_rag.adapters.storage.tables import ExperimentRunRow
from clinic_rag.application.experiments.runner import (
    ExperimentRunner,
    ExperimentRuntime,
    ProgressUpdate,
)
from clinic_rag.application.experiments.spec import build_experiment_spec
from clinic_rag.bootstrap import build_container
from clinic_rag.config import Settings
from clinic_rag.domain.errors import ClinicRagError

router = APIRouter(prefix="/experiments", tags=["experiments"])
SAMPLE_DATA = Path(__file__).resolve().parents[3] / "sample_data"


def _runtime_factory(settings: Settings) -> Callable[[Settings], ExperimentRuntime]:
    return cast(Callable[[Settings], ExperimentRuntime], build_container)


def _presets() -> list[str]:
    root = SAMPLE_DATA / "experiments"
    return sorted(path.stem for path in root.glob("*.yaml"))


@router.get("")
def list_experiments(services: Services, principal: OperatorDep) -> dict[str, Any]:
    """List experiment runs recorded through the API."""
    del principal
    with services.engine.connect() as conn:
        rows = conn.execute(select(ExperimentRunRow).order_by(ExperimentRunRow.ts.desc())).all()
    items = [
        {
            "id": row._mapping["id"],
            "ts": row._mapping["ts"],
            "name": row._mapping["name"],
            "status": row._mapping["status"],
            "progress": row._mapping["progress"],
            "summary": row._mapping["summary"],
        }
        for row in rows
    ]
    return {"items": items, "total": len(items)}


@router.get("/presets")
def experiment_presets(services: Services, principal: OperatorDep) -> dict[str, Any]:
    """List the bundled experiment presets."""
    del services, principal
    return {"items": _presets()}


@router.get("/{experiment_id}")
def get_experiment(
    experiment_id: str, services: Services, principal: OperatorDep
) -> dict[str, Any]:
    """Return one experiment result document."""
    del principal
    with services.engine.connect() as conn:
        row = conn.execute(
            select(ExperimentRunRow).where(ExperimentRunRow.id == experiment_id)
        ).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "not_found", "message": "Experimento no encontrado."}},
        )
    path = row._mapping["result_path"]
    if not path:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={"error": {"code": "not_ready", "message": "El experimento aún no terminó."}},
        )
    return dict(FileReportStore().read(path))


@router.post("", status_code=status.HTTP_202_ACCEPTED)
def start_experiment(
    body: ExperimentRunRequest, services: Services, principal: AdminDep
) -> dict[str, Any]:
    """Start an experiment grid in the background (admin)."""
    del principal
    repo = YamlDatasetRepository(SAMPLE_DATA)
    try:
        if body.spec_yaml:
            raw = yaml.safe_load(body.spec_yaml)
            spec = build_experiment_spec(raw)
        else:
            spec = repo.load_experiment_spec(body.preset or "quick")
    except (ClinicRagError, ValueError, yaml.YAMLError) as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail={"error": {"code": "invalid_spec", "message": str(exc)}},
        ) from exc
    effective = services.settings.model_copy(update={"fake": body.fake})

    def run(job: Any) -> dict[str, Any]:
        store = FileReportStore()
        target = services.data_dir / "runs" / job.id

        def progress(update: ProgressUpdate) -> None:
            job.progress = update.completed / max(1, update.total)
            job.emit(
                "progress",
                {
                    "done": update.completed,
                    "total": update.total,
                    "label": update.message,
                    "stage": update.stage,
                },
            )

        with services.engine.begin() as conn:
            conn.execute(
                insert(ExperimentRunRow).values(
                    id=job.id,
                    ts=SystemClock().now().isoformat(),
                    name=spec.name,
                    status="running",
                    spec=spec.model_dump(mode="json"),
                    progress=0.0,
                    result_path=None,
                    summary=None,
                )
            )
        runner = ExperimentRunner(
            runtime_factory=_runtime_factory(effective),
            dataset_repository=repo,
            corpus_root=SAMPLE_DATA,
            settings=effective,
            clock=SystemClock(),
            ids=FixedIds(job.id),
        )
        result = runner.run(
            spec,
            profile="fake" if effective.fake else "real",
            progress_cb=progress,
        )
        store.write_json(target / "experiment.json", result)
        charts = target / "charts"
        charts.mkdir(parents=True, exist_ok=True)
        for name, content in render_experiment_assets(result).items():
            (charts / name).write_text(content, encoding="utf-8")
        with services.engine.begin() as conn:
            conn.execute(
                update(ExperimentRunRow)
                .where(ExperimentRunRow.id == job.id)
                .values(
                    status="done",
                    progress=1.0,
                    result_path=str(target / "experiment.json"),
                    summary={
                        "best": result.best.model_dump(mode="json"),
                        "runs": len(result.runs),
                    },
                )
            )
        return result.model_dump(mode="json")

    job = services.jobs.submit("experiment.run", run)
    return {"job_id": job.id, "experiment_id": job.id}


__all__ = ["SAMPLE_DATA", "router"]
