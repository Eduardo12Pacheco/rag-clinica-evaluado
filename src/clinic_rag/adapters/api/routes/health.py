"""Health and readiness endpoints (S44, S59, T15)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import httpx
from fastapi import APIRouter, Response, status
from sqlalchemy import text

from clinic_rag import __version__
from clinic_rag.adapters.api.deps import Services
from clinic_rag.application.ports import DocumentFilters

router = APIRouter(tags=["health"])
MIGRATION_HEAD = "0002_auth"


def ui_built(ui_dir: Path | None) -> bool:
    """Return whether a built SPA ``index.html`` is available."""
    if ui_dir is not None:
        return (ui_dir / "index.html").is_file()
    return (Path(__file__).resolve().parents[3] / "web" / "static" / "index.html").is_file()


def _migrations_at_head(services: Services) -> bool:
    with services.engine.connect() as conn:
        try:
            version = conn.execute(text("SELECT version_num FROM alembic_version")).scalar_one()
        except Exception:
            return False
    return str(version) == MIGRATION_HEAD


def _chat_ok(services: Services) -> bool:
    settings = services.settings
    if settings.fake or settings.chat_provider == "fake":
        return True
    if settings.chat_provider != "ollama":
        return True
    try:
        response = httpx.get(f"{settings.ollama_url.rstrip('/')}/api/tags", timeout=0.5)
    except httpx.HTTPError:
        return False
    return response.status_code == httpx.codes.OK


def readiness(services: Services) -> tuple[bool, dict[str, Any]]:
    """Compute the readiness payload shared by ``/ready`` and tests."""
    settings = services.settings
    chunks = services.container.lexical.count()
    profile = services.container.embeddings.profile
    missing = len(services.container.document_store.missing_embeddings(profile))
    migrations = _migrations_at_head(services)
    payload: dict[str, Any] = {
        "ready": False,
        "db": True,
        "migrations": migrations,
        "vector_backend": services.container.vector_backend,
        "embeddings": {
            "provider": profile.provider,
            "model": profile.model,
            "dim": profile.dim,
            "missing": missing,
        },
        "chat": {
            "provider": "fake" if settings.fake else settings.chat_provider,
            "model": "heuristic" if settings.fake else settings.chat_model,
            "ok": _chat_ok(services),
        },
        "reranker": {
            "provider": "none" if settings.fake else settings.rerank_provider,
            "ready": services.container.reranker is not None,
        },
        "ui_built": ui_built(settings.ui_dir),
        "documents": services.container.document_store.count_documents(DocumentFilters(limit=200)),
        "chunks": chunks,
    }
    payload["ready"] = bool(migrations and chunks > 0 and missing == 0 and payload["chat"]["ok"])
    return bool(payload["ready"]), payload


@router.get("/health")
def health() -> dict[str, Any]:
    """Liveness probe: the process is up."""
    return {"status": "ok", "version": __version__}


@router.get("/ready")
def ready(services: Services, response: Response) -> dict[str, Any]:
    """Readiness probe: migrations, index, embeddings and chat provider."""
    ok, payload = readiness(services)
    if not ok:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return payload


__all__ = ["MIGRATION_HEAD", "readiness", "router", "ui_built"]
