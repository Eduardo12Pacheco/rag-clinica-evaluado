"""Build the configured embedding adapter from settings (D11)."""

from __future__ import annotations

from clinic_rag.adapters.embeddings.fake import FakeEmbeddings
from clinic_rag.adapters.embeddings.ollama import OllamaEmbeddings
from clinic_rag.adapters.embeddings.openai import OpenAIEmbeddings
from clinic_rag.adapters.secrets import get_openai_key
from clinic_rag.application.ports import EmbeddingsPort
from clinic_rag.config import Settings
from clinic_rag.domain.errors import ConfigError

OPENAI_KEY_HINT = (
    "OpenAI embeddings require an API key: set OPENAI_API_KEY or save it in the "
    "clinic data directory (write-only in the UI)."
)


def build_embeddings(settings: Settings) -> EmbeddingsPort:
    """Return fake, Ollama or OpenAI embeddings according to the effective settings."""
    provider = "fake" if settings.fake else settings.embedding_provider
    if provider == "fake":
        return FakeEmbeddings()
    if provider == "ollama":
        return OllamaEmbeddings(
            base_url=settings.ollama_url,
            model=settings.embedding_model,
            timeout_s=float(settings.request_timeout_s),
        )
    if provider == "openai":
        api_key = get_openai_key(settings.data_dir)
        if not api_key:
            raise ConfigError(OPENAI_KEY_HINT)
        return OpenAIEmbeddings(
            base_url=settings.openai_base_url,
            api_key=api_key,
            model=settings.openai_embedding_model,
            timeout_s=float(settings.request_timeout_s),
        )
    raise ConfigError(f"Unsupported embedding provider: {provider!r}")
