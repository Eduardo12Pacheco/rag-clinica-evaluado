"""Settings, model status and index maintenance endpoints (S44, D31, T15)."""

from __future__ import annotations

import time
from typing import Any

import httpx
from fastapi import APIRouter, HTTPException, status

from clinic_rag.adapters.api.deps import (
    OVERRIDABLE_KEYS,
    AdminDep,
    OperatorDep,
    Services,
    effective_settings,
    load_overrides,
    save_overrides,
    settings_sources,
)
from clinic_rag.adapters.api.schemas import OpenAiKeyRequest, TestConnectionRequest
from clinic_rag.adapters.rerank.model_store import HfModelStore
from clinic_rag.adapters.secrets import openai_key_status, save_openai_key
from clinic_rag.config import Settings

router = APIRouter(tags=["settings"])


def _settings_payload(services: Services) -> dict[str, Any]:
    overrides = load_overrides(services.engine)
    effective = effective_settings(services.settings, overrides)
    values = effective.model_dump(mode="json")
    values["openai_key"] = openai_key_status(services.data_dir).model_dump(mode="json")
    return {
        "values": values,
        "sources": settings_sources(services.settings, overrides),
        "overridable": list(OVERRIDABLE_KEYS),
    }


@router.get("/settings")
def get_settings(services: Services, principal: OperatorDep) -> dict[str, Any]:
    """Return effective settings plus each key's source (env/db/default)."""
    del principal
    return _settings_payload(services)


@router.put("/settings")
def update_settings(
    body: dict[str, Any], services: Services, principal: AdminDep
) -> dict[str, Any]:
    """Validate and persist a partial settings update (admin only)."""
    if not body:
        raise HTTPException(
            status_code=422,
            detail={"error": {"code": "empty_update", "message": "No se enviaron ajustes."}},
        )
    unknown = sorted(set(body) - set(OVERRIDABLE_KEYS))
    if unknown:
        raise HTTPException(
            status_code=422,
            detail={
                "error": {
                    "code": "invalid_settings",
                    "message": f"Ajustes no modificables: {', '.join(unknown)}",
                }
            },
        )
    try:
        Settings.model_validate({**services.settings.model_dump(), **body})
    except ValueError as exc:
        raise HTTPException(
            status_code=422,
            detail={"error": {"code": "invalid_settings", "message": str(exc)}},
        ) from exc
    before = load_overrides(services.engine)
    after = save_overrides(
        services.engine, body, actor=principal.name, clock=services.container.clock
    )
    services.container.audit.append(
        "api",
        "settings.changed",
        None,
        {"keys": sorted(body), "before": sorted(before), "after": sorted(after)},
    )
    return _settings_payload(services)


@router.put("/settings/openai-key")
def put_openai_key(
    body: OpenAiKeyRequest, services: Services, principal: AdminDep
) -> dict[str, Any]:
    """Store the OpenAI key write-only (0600 file); never echo it back."""
    save_openai_key(services.data_dir, body.api_key)
    services.container.audit.append(
        "api", "settings.changed", "openai_key", {"configured": True, "actor": principal.name}
    )
    return {"configured": True, "source": "file"}


@router.post("/settings/test-connection")
def test_connection(
    body: TestConnectionRequest, services: Services, principal: AdminDep
) -> dict[str, Any]:
    """Probe the configured provider without exposing credentials."""
    del principal
    settings = services.settings
    started = time.perf_counter()
    provider = settings.chat_provider if body.target == "chat" else settings.embedding_provider
    if settings.fake or provider == "fake":
        return {"ok": True, "detail": "fake", "latency_ms": 0.0}
    if provider == "openai":
        configured = openai_key_status(services.data_dir).configured
        detail = "key configured" if configured else "missing OPENAI_API_KEY"
        return {
            "ok": configured,
            "detail": detail,
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 3),
        }
    try:
        response = httpx.get(f"{settings.ollama_url.rstrip('/')}/api/tags", timeout=2.0)
    except httpx.HTTPError as exc:
        return {
            "ok": False,
            "detail": str(exc),
            "latency_ms": round((time.perf_counter() - started) * 1000.0, 3),
        }
    return {
        "ok": response.status_code == httpx.codes.OK,
        "detail": f"HTTP {response.status_code}",
        "latency_ms": round((time.perf_counter() - started) * 1000.0, 3),
    }


@router.get("/models/status")
def models_status(services: Services, principal: OperatorDep) -> dict[str, Any]:
    """Return chat, embedding and reranker availability."""
    del principal
    settings = services.settings
    store = HfModelStore(settings.data_dir, variant=settings.rerank_onnx_variant)
    reranker = store.status()
    return {
        "chat": {
            "provider": "fake" if settings.fake else settings.chat_provider,
            "model": "heuristic" if settings.fake else settings.chat_model,
            "ok": settings.fake or settings.chat_provider == "fake",
        },
        "embeddings": {
            "provider": services.container.embeddings.profile.provider,
            "model": services.container.embeddings.profile.model,
            "dim": services.container.embeddings.profile.dim,
        },
        "reranker": {
            "provider": settings.rerank_provider,
            "downloaded": reranker.downloaded,
            "bytes": reranker.bytes,
            "variant": reranker.variant,
        },
    }


@router.post("/models/reranker/pull", status_code=status.HTTP_202_ACCEPTED)
def pull_reranker(services: Services, principal: AdminDep) -> dict[str, Any]:
    """Download and checksum-verify the optional ONNX reranker in a job."""
    del principal
    store = HfModelStore(services.settings.data_dir, variant=services.settings.rerank_onnx_variant)

    def run(job: Any) -> dict[str, Any]:
        def progress(done: int, total: int) -> None:
            job.progress = done / max(1, total)
            job.emit("progress", {"done": done, "total": total, "label": "descargando"})

        files = store.pull(progress)
        services.container.audit.append(
            "api", "model.pull", "reranker", {"variant": store.status().variant}
        )
        return {"tokenizer": str(files.tokenizer), "model": str(files.model)}

    job = services.jobs.submit("model.pull", run)
    return {"job_id": job.id}


@router.post("/index/embed", status_code=status.HTTP_202_ACCEPTED)
def embed_missing(services: Services, principal: AdminDep) -> dict[str, Any]:
    """Embed every chunk missing a vector in the active profile."""

    def run(job: Any) -> dict[str, Any]:
        job.emit("progress", {"done": 0, "total": 1, "label": "embediendo"})
        embedded = services.container.retrieval.ensure_embeddings()
        job.emit("progress", {"done": 1, "total": 1, "label": "listo"})
        return {"embedded": embedded}

    del principal
    job = services.jobs.submit("index.embed", run)
    return {"job_id": job.id}


__all__ = ["router"]
