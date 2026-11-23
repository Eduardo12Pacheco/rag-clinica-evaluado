"""Evaluation, experiment and job endpoints (T15 acceptance)."""

from __future__ import annotations

import json

from support.api_client import csrf_headers, login


def _sse_events(raw: str) -> list[tuple[str, dict]]:
    events: list[tuple[str, dict]] = []
    name = None
    for line in raw.splitlines():
        if line.startswith("event: "):
            name = line.removeprefix("event: ")
        elif line.startswith("data: ") and name is not None:
            events.append((name, json.loads(line.removeprefix("data: "))))
    return events


def test_eval_dataset_reports_counts_and_questions(client) -> None:
    login(client, "recepcion")
    response = client.get("/api/v1/eval/dataset")

    assert response.status_code == 200
    payload = response.json()
    assert len(payload["items"]) == 134
    assert payload["counts"]["single_hop"] == 40
    assert payload["dataset"]["version"] == 1
    filtered = client.get("/api/v1/eval/dataset?category=access_control")
    assert len(filtered.json()["items"]) == 14


def test_quick_eval_job_streams_progress_and_persists_the_report(client) -> None:
    csrf = login(client, "recepcion")
    started = client.post(
        "/api/v1/eval/runs",
        json={"kind": "quick", "fake": True},
        headers=csrf_headers(csrf),
    )

    assert started.status_code == 202, started.text
    job_id = started.json()["job_id"]
    run_id = started.json()["run_id"]
    stream = client.get(f"/api/v1/jobs/{job_id}/events")
    events = _sse_events(stream.text)
    assert events[0][0] == "progress"
    assert events[-1][0] == "done"
    assert "result" in [name for name, _ in events]

    report = client.get(f"/api/v1/eval/runs/{run_id}")
    assert report.status_code == 200
    payload = report.json()
    assert payload["kind"] == "quick"
    assert len(payload["questions"]) == 40
    assert payload["metrics"]["leak_count"]["mean"] == 0.0
    assert client.get(f"/api/v1/jobs/{job_id}").json()["status"] == "done"
    runs = client.get("/api/v1/eval/runs").json()
    assert any(item["id"] == run_id for item in runs["items"])


def test_full_eval_requires_an_admin_session(client) -> None:
    csrf = login(client, "recepcion")
    response = client.post(
        "/api/v1/eval/runs",
        json={"kind": "full", "fake": True},
        headers=csrf_headers(csrf),
    )

    assert response.status_code == 403


def test_quick_experiment_job_produces_a_result_document(client) -> None:
    csrf = login(client)
    started = client.post(
        "/api/v1/experiments",
        json={"preset": "quick", "fake": True},
        headers=csrf_headers(csrf),
    )

    assert started.status_code == 202, started.text
    job_id = started.json()["job_id"]
    experiment_id = started.json()["experiment_id"]
    stream = client.get(f"/api/v1/jobs/{job_id}/events")
    assert _sse_events(stream.text)[-1][0] == "done"

    result = client.get(f"/api/v1/experiments/{experiment_id}")
    assert result.status_code == 200, result.text
    payload = result.json()
    assert payload["schema_version"] == "clinic_rag.experiment/v1"
    assert len(payload["runs"]) == 4
    assert payload["best"]["run_id"]
    presets = client.get("/api/v1/experiments/presets").json()
    assert {"default", "analyzer", "quick"} <= set(presets["items"])


def test_job_not_found_is_404(client) -> None:
    login(client)
    assert client.get("/api/v1/jobs/job_missing").status_code == 404
    assert client.get("/api/v1/jobs/job_missing/events").status_code == 404
