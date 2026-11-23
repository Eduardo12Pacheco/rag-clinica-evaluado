"""Evaluation dataset, history and run endpoints (S38, S51, T15)."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import insert, select

from clinic_rag.adapters.api.deps import OperatorDep, Services
from clinic_rag.adapters.api.jobs import FixedIds
from clinic_rag.adapters.api.schemas import EvalRunRequest
from clinic_rag.adapters.evaldata.yaml_repository import YamlDatasetRepository
from clinic_rag.adapters.reporting.store import FileReportStore
from clinic_rag.adapters.storage.clock import SystemClock
from clinic_rag.adapters.storage.tables import EvalRunRow
from clinic_rag.application.evaluation.runner import EvalRunner, EvalRuntime
from clinic_rag.bootstrap import build_container
from clinic_rag.config import Settings

router = APIRouter(prefix="/eval", tags=["evaluation"])
SAMPLE_DATA = Path(__file__).resolve().parents[3] / "sample_data"


def _runtime_factory(settings: Settings) -> Callable[[Path], EvalRuntime]:
    return cast(
        Callable[[Path], EvalRuntime],
        lambda home: build_container(settings.model_copy(update={"home": home})),
    )


@router.get("/dataset")
def eval_dataset(
    services: Services,
    principal: OperatorDep,
    category: str | None = Query(default=None),
) -> dict[str, Any]:
    """Return the committed golden questions and their category counts."""
    del services, principal
    repo = YamlDatasetRepository(SAMPLE_DATA)
    dataset = repo.load_golden()
    questions = dataset.select(categories=(category,) if category else ())
    counts: dict[str, int] = {}
    for item in dataset.questions:
        counts[item.category] = counts.get(item.category, 0) + 1
    return {
        "items": [
            {
                "id": item.id,
                "cat": item.category,
                "role": item.role.value,
                "q": item.question,
                "exp": item.expected,
                "kf": list(item.key_facts),
                "mn": list(item.must_not),
                "quick": item.quick,
            }
            for item in questions
        ],
        "counts": counts,
        "total": len(questions),
        "dataset": {"name": dataset.name, "version": dataset.version, "n": len(dataset.questions)},
    }


@router.get("/runs")
def list_eval_runs(services: Services, principal: OperatorDep) -> dict[str, Any]:
    """List evaluation runs recorded through the API."""
    del principal
    with services.engine.connect() as conn:
        rows = conn.execute(select(EvalRunRow).order_by(EvalRunRow.ts.desc())).all()
    items = [
        {
            "id": row._mapping["id"],
            "ts": row._mapping["ts"],
            "kind": row._mapping["kind"],
            "profile": row._mapping["profile"],
            "status": row._mapping["status"],
            "progress": row._mapping["progress"],
            "metrics": (row._mapping["summary"] or {}).get("metrics", {}),
        }
        for row in rows
    ]
    return {"items": items, "total": len(items)}


@router.get("/runs/{run_id}")
def get_eval_run(run_id: str, services: Services, principal: OperatorDep) -> dict[str, Any]:
    """Return the full report of one evaluation run."""
    del principal
    with services.engine.connect() as conn:
        row = conn.execute(select(EvalRunRow).where(EvalRunRow.id == run_id)).first()
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail={"error": {"code": "not_found", "message": "Evaluación no encontrada."}},
        )
    return dict(row._mapping["summary"] or {})


@router.post("/runs", status_code=status.HTTP_202_ACCEPTED)
def start_eval_run(
    body: EvalRunRequest, services: Services, principal: OperatorDep
) -> dict[str, Any]:
    """Start a quick (operator) or full (admin) evaluation background job."""
    if body.kind == "full" and not principal.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail={
                "error": {
                    "code": "forbidden",
                    "message": "La evaluación completa requiere una sesión de administrador.",
                }
            },
        )
    effective = services.settings.model_copy(update={"fake": body.fake, "judge": body.judge})

    def run(job: Any) -> dict[str, Any]:
        repo = YamlDatasetRepository(SAMPLE_DATA)
        dataset = repo.load_golden()
        runner = EvalRunner(
            runtime_factory=_runtime_factory(effective),
            dataset_repository=repo,
            corpus_root=SAMPLE_DATA,
            settings=effective,
            clock=SystemClock(),
            ids=FixedIds(job.id),
        )
        job.emit("progress", {"done": 0, "total": 1, "label": "evaluando"})
        report = runner.run(
            dataset,
            kind=body.kind,
            profile="fake" if effective.fake else "real",
            categories=tuple(body.categories),
        )
        target = services.data_dir / "runs" / job.id
        FileReportStore().write_json(target / "eval-report.json", report)
        with services.engine.begin() as conn:
            conn.execute(
                insert(EvalRunRow).values(
                    id=report.run_id,
                    ts=report.ts,
                    kind=report.kind,
                    profile=report.profile,
                    models=report.models,
                    dataset_sha256=report.dataset.sha256,
                    summary=report.model_dump(mode="json"),
                    report_path=str(target / "eval-report.json"),
                    status="done",
                    progress=1.0,
                )
            )
        job.emit("progress", {"done": 1, "total": 1, "label": "completada"})
        return report.model_dump(mode="json")

    job = services.jobs.submit("eval.run", run)
    return {"job_id": job.id, "run_id": job.id}


__all__ = ["SAMPLE_DATA", "router"]
