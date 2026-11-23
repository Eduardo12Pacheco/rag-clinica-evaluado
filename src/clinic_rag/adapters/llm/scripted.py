"""Deterministic scripted chat model for unit tests and graph fixtures (D12).

The script maps each ``LlmTask`` to an ordered list of payloads or callables.
Every payload is validated against the request schema before it is returned, so
a test fixture cannot silently feed an invalid object into a node boundary.
"""

from __future__ import annotations

import json
import math
import time
from collections.abc import Callable, Mapping, Sequence
from typing import Any

from pydantic import ValidationError

from clinic_rag.application.ports import JsonRequest, JsonResult, LlmTask
from clinic_rag.domain.errors import LlmProtocolError
from clinic_rag.domain.models import TokenUsage

ScriptStep = Mapping[str, Any] | Callable[[JsonRequest[Any]], Mapping[str, Any]]


def estimate_tokens(text: str) -> int:
    """Cheap deterministic token estimate (``ceil(len/4)``)."""
    return max(1, math.ceil(len(text) / 4))


class ScriptedChatModel:
    """Replays a per-task script and records every request it receives."""

    def __init__(
        self,
        script: Mapping[LlmTask, Sequence[ScriptStep]],
        *,
        name: str = "scripted",
    ) -> None:
        self._script = {task: list(steps) for task, steps in script.items()}
        self._indices: dict[LlmTask, int] = {}
        self._name = name
        self.requests: list[JsonRequest[Any]] = []

    @property
    def name(self) -> str:
        """Name shown in traces."""
        return self._name

    def complete_json(self, request: JsonRequest[Any]) -> JsonResult[Any]:
        """Return the next scripted payload for the requested task."""
        self.requests.append(request)
        steps = self._script.get(request.task, [])
        index = self._indices.get(request.task, 0)
        if index >= len(steps):
            raise LlmProtocolError(
                f"Scripted model has no step {index + 1} for task {request.task.value!r}."
            )
        self._indices[request.task] = index + 1
        step = steps[index]
        payload = step(request) if callable(step) else step
        raw = json.dumps(payload, ensure_ascii=False, sort_keys=True)
        started = time.perf_counter()
        try:
            value = request.schema.model_validate(payload)
        except ValidationError as exc:
            raise LlmProtocolError(
                f"Scripted payload for task {request.task.value!r} is invalid: {exc}"
            ) from exc
        latency_ms = (time.perf_counter() - started) * 1000.0
        prompt_text = f"{request.system}\n{json.dumps(request.user_json, ensure_ascii=False)}"
        usage = TokenUsage(
            prompt=estimate_tokens(prompt_text),
            completion=estimate_tokens(raw),
        )
        return JsonResult(value=value, usage=usage, latency_ms=latency_ms, raw=raw)
