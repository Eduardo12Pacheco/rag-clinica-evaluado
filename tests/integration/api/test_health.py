"""Health and readiness endpoints (T15 acceptance)."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from clinic_rag.adapters.api.app import create_app
from clinic_rag.config import Settings


def test_health_is_public_and_reports_version(client) -> None:
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["version"]


def test_ready_is_503_on_an_unseeded_home(tmp_path: Path) -> None:
    app = create_app(Settings(home=tmp_path, fake=True))
    with TestClient(app) as client:
        response = client.get("/api/v1/ready")

    assert response.status_code == 503
    assert response.json()["ready"] is False
    assert response.json()["chunks"] == 0


def test_ready_reports_every_dependency_after_seed(client) -> None:
    response = client.get("/api/v1/ready")

    assert response.status_code == 200, response.text
    payload = response.json()
    assert payload["ready"] is True
    assert payload["chunks"] == 86
    assert payload["embeddings"]["missing"] == 0
    assert payload["vector_backend"] in {"sqlite-vec", "bruteforce"}
    assert payload["chat"]["ok"] is True
    assert payload["ui_built"] is False
    assert payload["migrations"] is True


def test_ready_reports_the_built_spa(tmp_path: Path) -> None:
    ui_dir = tmp_path / "ui"
    ui_dir.mkdir()
    (ui_dir / "index.html").write_text('<!doctype html><div id="root"></div>', encoding="utf-8")
    app = create_app(Settings(home=tmp_path, fake=True, ui_dir=ui_dir))
    with TestClient(app) as client:
        response = client.get("/api/v1/ready")

    assert response.status_code == 503  # unseeded, but the SPA build is detected
    assert response.json()["ui_built"] is True
