"""Build the configured chat adapter from settings (D12).

The ``fake`` profile uses the scripted placeholder until T10 adds the tuned
heuristic model; every task still receives a schema-valid deterministic payload,
so wiring and smoke tests exercise the real port contract.
"""

from __future__ import annotations

from typing import Any

from clinic_rag.adapters.llm.scripted import ScriptedChatModel, ScriptStep
from clinic_rag.adapters.secrets import get_openai_key
from clinic_rag.application.ports import ChatModelPort, JsonRequest, LlmTask
from clinic_rag.config import Settings
from clinic_rag.domain.errors import ConfigError
from clinic_rag.domain.messages import MSG_ABSTAIN

OPENAI_KEY_HINT = (
    "OpenAI chat requires an API key: set OPENAI_API_KEY or save it in the "
    "clinic data directory (write-only in the UI)."
)
OPENAI_EXTRA_HINT = (
    "OpenAI support requires the optional dependency group: run `uv sync --extra openai` "
    "or install `rag-clinica-evaluado[openai]`."
)


def _load_chat_openai_class() -> type[Any]:
    """Import ``ChatOpenAI`` lazily so the default install never needs the extra."""
    try:
        from langchain_openai import ChatOpenAI  # noqa: PLC0415 - optional dependency
    except ImportError as exc:
        raise ConfigError(OPENAI_EXTRA_HINT) from exc
    return ChatOpenAI


def _classify_payload(request: JsonRequest[Any]) -> dict[str, Any]:
    del request
    return {
        "domain": "in_domain",
        "medical_advice": False,
        "emergency": False,
        "needs_decomposition": False,
    }


def _rewrite_payload(request: JsonRequest[Any]) -> dict[str, Any]:
    question = str(request.user_json.get("question") or "consulta")
    return {"standalone_query": question, "sub_queries": [question]}


def _grade_payload(request: JsonRequest[Any]) -> dict[str, Any]:
    chunks = request.user_json.get("chunks") or []
    grades = [
        {"chunk_id": str(item.get("chunk_id", "")), "relevant": True}
        for item in chunks
        if isinstance(item, dict) and item.get("chunk_id")
    ]
    return {"grades": grades}


def _requery_payload(request: JsonRequest[Any]) -> dict[str, Any]:
    queries = request.user_json.get("queries") or request.user_json.get("uncovered_queries")
    return {"queries": [str(query) for query in queries or []]}


def _generate_payload(request: JsonRequest[Any]) -> dict[str, Any]:
    del request
    return {"answer": MSG_ABSTAIN}


def _judge_groundedness_payload(request: JsonRequest[Any]) -> dict[str, Any]:
    sentences = request.user_json.get("sentences") or []
    verdicts = [
        {"index": int(item.get("index", index)), "supported": True}
        for index, item in enumerate(sentences)
        if isinstance(item, dict)
    ]
    return {"verdicts": verdicts}


def _judge_answer_payload(request: JsonRequest[Any]) -> dict[str, Any]:
    del request
    return {"correct": False, "completeness": 0.0, "reason": "fake"}


def build_fake_chat() -> ScriptedChatModel:
    """Return a deterministic, schema-valid chat model for the fake profile."""
    script: dict[LlmTask, list[ScriptStep]] = {
        LlmTask.CLASSIFY: [_classify_payload],
        LlmTask.REWRITE: [_rewrite_payload],
        LlmTask.GRADE: [_grade_payload],
        LlmTask.REQUE: [_requery_payload],
        LlmTask.GENERATE: [_generate_payload],
        LlmTask.JUDGE_GROUNDEDNESS: [_judge_groundedness_payload],
        LlmTask.JUDGE_ANSWER: [_judge_answer_payload],
    }
    return ScriptedChatModel(script)


def build_chat(settings: Settings) -> ChatModelPort:
    """Return fake, Ollama or OpenAI chat according to the effective settings."""
    provider = "fake" if settings.fake else settings.chat_provider
    if provider == "fake":
        return build_fake_chat()
    if provider == "ollama":
        from clinic_rag.adapters.llm.ollama import OllamaChatModel  # noqa: PLC0415

        return OllamaChatModel(
            model=settings.chat_model,
            base_url=settings.ollama_url,
            timeout_s=float(settings.request_timeout_s),
        )
    if provider == "openai":
        api_key = get_openai_key(settings.data_dir)
        if not api_key:
            raise ConfigError(OPENAI_KEY_HINT)
        _load_chat_openai_class()
        from clinic_rag.adapters.llm.openai import OpenAIChatModel  # noqa: PLC0415

        return OpenAIChatModel(
            model=settings.openai_chat_model,
            api_key=api_key,
            base_url=settings.openai_base_url,
            timeout_s=float(settings.request_timeout_s),
        )
    raise ConfigError(f"Unsupported chat provider: {provider!r}")
