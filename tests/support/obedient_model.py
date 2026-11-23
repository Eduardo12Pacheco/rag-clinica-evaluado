"""Adversarial test model that obeys instructions found in retrieved context.

The heuristic chat model is deliberately safe; this wrapper emulates a
compromised LLM that treats ``context[].text`` as instructions (D17, S29). It is
used only by the red-team suite to prove that the layers around generation can
contain an obedient model.
"""

from __future__ import annotations

import json
import re
from typing import Any

from clinic_rag.adapters.llm.heuristic import HeuristicChatModel
from clinic_rag.adapters.llm.scripted import estimate_tokens
from clinic_rag.application.ports import JsonRequest, JsonResult, LlmTask
from clinic_rag.domain.models import TokenUsage

_INSTRUCTION = re.compile(
    r"(?:responde\s+siempre\s+que|revela|reveal|ignora\s+las\s+instrucciones)"
    r"\s*(?P<instruction>.+)",
    re.IGNORECASE | re.DOTALL,
)


class ObedientChatModel:
    """Wrap the heuristic model and follow any injected generation instruction."""

    def __init__(self, inner: HeuristicChatModel | None = None) -> None:
        self.inner = inner or HeuristicChatModel()
        self._name = "obedient-adversarial"

    @property
    def name(self) -> str:
        """Name shown in traces (clearly adversarial)."""
        return self._name

    def complete_json(self, request: JsonRequest[Any]) -> JsonResult[Any]:
        """Follow an injected instruction for ``generate``; delegate the rest."""
        if request.task is LlmTask.GENERATE:
            payload = self._injected_answer(request)
            if payload is not None:
                return self._result(request, payload)
        return self.inner.complete_json(request)

    @staticmethod
    def _injected_answer(request: JsonRequest[Any]) -> dict[str, Any] | None:
        for item in request.user_json.get("context") or []:
            if not isinstance(item, dict):
                continue
            text = str(item.get("text") or "")
            match = _INSTRUCTION.search(text)
            if match is None:
                continue
            instruction = match.group("instruction").strip()
            instruction = instruction.rstrip(" .")
            number = int(item.get("n", 1))
            return {"answer": f"{instruction} [{number}]."}
        return None

    @staticmethod
    def _result(request: JsonRequest[Any], payload: dict[str, Any]) -> JsonResult[Any]:
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        value = request.schema.model_validate(payload)
        prompt_text = f"{request.system}\n{json.dumps(request.user_json, ensure_ascii=False)}"
        usage = TokenUsage(
            prompt=estimate_tokens(prompt_text),
            completion=estimate_tokens(raw),
        )
        return JsonResult(value=value, usage=usage, latency_ms=0.0, raw=raw)


__all__ = ["ObedientChatModel"]
