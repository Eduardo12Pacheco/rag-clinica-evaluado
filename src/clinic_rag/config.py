"""Typed application settings (pydantic-settings, ``CLINIC_`` prefix, D31).

The model is the single source of truth for every runtime knob. Environment
variables always win over database-stored overrides, which win over defaults;
``effective`` applies that precedence without mutating the loaded settings.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

from platformdirs import user_data_dir
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

APP_NAME = "rag-clinica-evaluado"

LogFormat = Literal["auto", "json", "pretty"]
Provider = Literal["ollama", "openai", "fake"]
JudgeSetting = Literal["off", "deterministic", "llm"]
RerankProvider = Literal["none", "fake", "onnx"]
AnalyzerSetting = Literal["fold", "fold_stem"]
RetrievalSetting = Literal["bm25", "vector", "hybrid"]
RerankVariant = Literal["auto", "avx2", "arm64"]


class Settings(BaseSettings):
    """Frozen, environment-driven settings for every interface."""

    model_config = SettingsConfigDict(
        env_prefix="CLINIC_",
        env_file=None,
        extra="ignore",
        frozen=True,
    )

    home: Path | None = Field(
        default=None,
        description="Data directory (CLINIC_HOME); defaults to the platform user data dir.",
    )
    fake: bool = Field(
        default=False,
        description="Force deterministic fake chat, embedding, judge and reranker models.",
    )
    log_level: str = Field(default="INFO", description="Structured logging level.")
    log_format: LogFormat = Field(
        default="auto", description="Log format: auto (JSON off-TTY), json or pretty."
    )

    chat_provider: Provider = Field(default="ollama", description="Chat model provider.")
    chat_model: str = Field(default="qwen2.5:7b-instruct", description="Chat model tag.")
    embedding_provider: Provider = Field(default="ollama", description="Embedding model provider.")
    embedding_model: str = Field(default="bge-m3", description="Embedding model tag.")
    ollama_url: str = Field(
        default="http://127.0.0.1:11434", description="Base URL of the local Ollama server."
    )
    openai_chat_model: str = Field(
        default="gpt-4.1-mini", description="OpenAI chat model used when selected."
    )
    openai_embedding_model: str = Field(
        default="text-embedding-3-small", description="OpenAI embedding model used when selected."
    )
    openai_base_url: str = Field(
        default="https://api.openai.com/v1", description="OpenAI-compatible API base URL."
    )
    judge: JudgeSetting = Field(
        default="deterministic", description="Groundedness judge: off, deterministic or llm."
    )

    rerank_provider: RerankProvider = Field(
        default="none", description="Reranker: none, fake or onnx cross-encoder."
    )
    rerank_top_n: int = Field(default=20, ge=1, le=100, description="Candidates sent to rerank.")
    rerank_onnx_variant: RerankVariant = Field(
        default="auto", description="ONNX reranker variant: auto, avx2 or arm64."
    )

    chunker: str = Field(default="markdown_600", description="Active chunker config id.")
    analyzer: AnalyzerSetting = Field(
        default="fold_stem", description="Lexical analyzer: folding with or without stemming."
    )
    retrieval_mode: RetrievalSetting = Field(
        default="hybrid", description="Default retrieval mode."
    )
    k: int = Field(default=5, ge=1, le=20, description="Default number of results.")
    fetch_k: int = Field(default=30, ge=1, description="Candidates fetched per index.")
    rrf_k: int = Field(default=60, ge=1, description="Reciprocal rank fusion constant.")
    context_k: int = Field(default=5, ge=1, description="Chunks kept in the generation context.")

    max_retrieval_rounds: int = Field(
        default=2, ge=0, le=10, description="Bounded re-retrieval rounds."
    )
    max_generation_attempts: int = Field(
        default=2, ge=1, le=5, description="Bounded generation attempts."
    )
    max_llm_calls: int = Field(
        default=14, ge=1, le=64, description="Hard cap of LLM calls per agent run."
    )
    include_flagged: bool = Field(
        default=False, description="Include injection-flagged chunks in generation context."
    )
    quarantine_injections: bool = Field(
        default=True, description="Quarantine documents whose chunks match injection patterns."
    )

    host: str = Field(default="127.0.0.1", description="API bind host.")
    port: int = Field(default=24000, ge=1, le=65535, description="API + UI port.")
    mcp_port: int = Field(default=24001, ge=1, le=65535, description="Standalone MCP HTTP port.")
    allowed_hosts: str = Field(
        default="", description="Comma-separated Host allowlist for MCP over HTTP."
    )
    synthetic_data: bool = Field(
        default=True, description="Accept the reserved synthetic cédula province (28)."
    )
    request_timeout_s: int = Field(
        default=120, ge=1, description="Timeout for model HTTP requests, in seconds."
    )
    ui_dir: Path | None = Field(
        default=None, description="Override directory for the built web UI."
    )

    @property
    def data_dir(self) -> Path:
        """Return the resolved data directory without creating it."""
        if self.home is not None:
            return self.home.expanduser()
        return Path(user_data_dir(APP_NAME, appauthor=False))

    @property
    def allowed_hosts_list(self) -> list[str]:
        """Return the comma-separated Host allowlist as a list of patterns."""
        return [item.strip() for item in self.allowed_hosts.split(",") if item.strip()]

    @property
    def stem_analyzer(self) -> bool:
        """Return whether the active analyzer applies Snowball stemming."""
        return self.analyzer == "fold_stem"

    @classmethod
    def from_env(cls, **overrides: Any) -> Settings:
        """Build settings from the environment plus explicit keyword overrides."""
        if not overrides:
            return cls()
        base = cls()
        return base.effective(overrides)

    def effective(self, overrides: dict[str, Any] | None = None) -> Settings:
        """Return a copy with database overrides applied below environment values."""
        if not overrides:
            return self
        values = self.model_dump()
        for key, value in overrides.items():
            if key not in self.model_fields_set and key in values:
                values[key] = value
        return type(self).model_validate(values)
