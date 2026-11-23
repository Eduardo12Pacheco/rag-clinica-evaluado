"""Build the configured reranker adapter from settings (D18)."""

from __future__ import annotations

from clinic_rag.adapters.rerank.fake import FakeReranker
from clinic_rag.adapters.rerank.model_store import HfModelStore
from clinic_rag.adapters.rerank.onnx import OnnxCrossEncoder
from clinic_rag.application.ports import RerankerPort
from clinic_rag.config import Settings
from clinic_rag.domain.errors import ConfigError

MISSING_MODEL_HINT = "The ONNX reranker is not downloaded. Run: clinic-rag models pull reranker"


def build_reranker(settings: Settings) -> RerankerPort | None:
    """Return a fake, ONNX or ``None`` reranker according to settings."""
    if settings.fake:
        return FakeReranker()
    provider = settings.rerank_provider
    if provider == "none":
        return None
    if provider == "fake":
        return FakeReranker()
    if provider == "onnx":
        store = HfModelStore(settings.data_dir, variant=settings.rerank_onnx_variant)
        if not store.status().downloaded:
            raise ConfigError(MISSING_MODEL_HINT)
        return OnnxCrossEncoder.from_paths(store.paths())
    raise ConfigError(f"Unsupported reranker provider: {provider!r}")


__all__ = ["MISSING_MODEL_HINT", "build_reranker"]
