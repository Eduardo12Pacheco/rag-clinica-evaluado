"""Execute the compiled graph: run, stream, persist trace and conversation (S30)."""

from __future__ import annotations

import hashlib
import time
from collections.abc import Iterator
from typing import Any, cast

from langgraph.checkpoint.base import BaseCheckpointSaver

from clinic_rag.application.graph import events
from clinic_rag.application.graph.builder import build_graph
from clinic_rag.application.graph.deps import GraphDeps
from clinic_rag.application.graph.state import RagState
from clinic_rag.application.services.conversations import ConversationService
from clinic_rag.domain.models import Answer, RagEvent, Role, RunOptions

ACTOR = "graph"


def _question_hash(question: str) -> str:
    return hashlib.sha256(question.encode("utf-8")).hexdigest()[:16]


class RagRunner:
    """Owns one compiled graph and the per-run persistence side effects."""

    def __init__(
        self,
        deps: GraphDeps,
        *,
        checkpointer: BaseCheckpointSaver[Any] | None = None,
    ) -> None:
        self.deps = deps
        self.checkpointer = checkpointer
        self.graph = build_graph(deps, checkpointer=checkpointer)

    # ------------------------------------------------------------------ public
    def run(
        self,
        question: str,
        *,
        role: Role = Role.PATIENT,
        options: RunOptions | None = None,
        conversation_id: str | None = None,
        channel: str = "sdk",
    ) -> Answer:
        """Run one question to completion and persist its trace."""
        started = time.perf_counter()
        run_id = self.deps.ids.new_run_id()
        input_state = self._input(question, role, options, conversation_id, channel, run_id)
        final = cast(
            RagState, self.graph.invoke(cast(Any, input_state), cast(Any, self._config(run_id)))
        )
        answer = self._answer(final, run_id, (time.perf_counter() - started) * 1000.0)
        self._persist(
            answer,
            question,
            channel,
            conversation_id,
            final.get("trace") or [],
            final.get("llm_log") or [],
        )
        return answer

    def stream(
        self,
        question: str,
        *,
        role: Role = Role.PATIENT,
        options: RunOptions | None = None,
        conversation_id: str | None = None,
        channel: str = "sdk",
    ) -> Iterator[RagEvent]:
        """Yield typed events while running the graph, then the final answer."""
        started = time.perf_counter()
        run_id = self.deps.ids.new_run_id()
        input_state = self._input(question, role, options, conversation_id, channel, run_id)
        yield events.run_started(run_id, Role(role).value)

        answer_payload: dict[str, Any] | None = None
        trace: list[dict[str, Any]] = []
        llm_log: list[dict[str, Any]] = []
        for mode, payload in self.graph.stream(
            cast(Any, input_state),
            cast(Any, self._config(run_id)),
            stream_mode=["updates", "custom"],
        ):
            if mode == "custom":
                if isinstance(payload, dict):
                    yield RagEvent(type=str(payload.get("type", "custom")), data=dict(payload))
                continue
            if not isinstance(payload, dict):
                continue
            for node, update in payload.items():
                if not isinstance(update, dict):
                    continue
                trace.extend(update.get("trace") or [])
                llm_log.extend(update.get("llm_log") or [])
                if "answer" in update:
                    answer_payload = dict(update["answer"])
                for event in events.events_from_update(str(node), update):
                    if event.type != "answer":
                        yield event

        if answer_payload is None:  # pragma: no cover - every path writes an answer
            raise RuntimeError("graph finished without an answer")
        answer = Answer.model_validate(answer_payload).model_copy(
            update={
                "trace_id": run_id,
                "latency_ms": round((time.perf_counter() - started) * 1000.0, 3),
            }
        )
        self._persist(answer, question, channel, conversation_id, trace, llm_log)
        yield RagEvent(type="answer", data=answer.model_dump(mode="json"))
        yield events.done(run_id, answer.latency_ms)

    # ----------------------------------------------------------------- helpers
    def _input(  # noqa: PLR0913, PLR0917 - explicit run inputs
        self,
        question: str,
        role: Role,
        options: RunOptions | None,
        conversation_id: str | None,
        channel: str,
        run_id: str,
    ) -> dict[str, Any]:
        history: list[dict[str, Any]] = []
        if conversation_id and self.deps.conversations is not None:
            turns = self.deps.conversations.history(
                conversation_id, self.deps.settings.history_turns
            )
            history = [turn.model_dump(mode="json") for turn in turns]
        input_state: dict[str, Any] = {
            "run_id": run_id,
            "question": question,
            "role": Role(role).value,
            "conversation_id": conversation_id,
            "channel": channel,
            "history": history,
        }
        if options is not None:
            input_state["options"] = options.model_dump(mode="json", exclude_unset=True)
        return input_state

    @staticmethod
    def _config(run_id: str) -> dict[str, Any]:
        return {"configurable": {"thread_id": run_id}}

    @staticmethod
    def _answer(state: RagState, run_id: str, latency_ms: float) -> Answer:
        payload = state.get("answer")
        if payload is None:  # pragma: no cover - every path writes an answer
            raise RuntimeError("graph finished without an answer")
        return Answer.model_validate(payload).model_copy(
            update={"trace_id": run_id, "latency_ms": round(latency_ms, 3)}
        )

    def _persist(  # noqa: PLR0913, PLR0917 - one persisted run
        self,
        answer: Answer,
        question: str,
        channel: str,
        conversation_id: str | None,
        trace: list[dict[str, Any]],
        llm_log: list[dict[str, Any]],
    ) -> None:
        if self.deps.trace_sink is not None:
            self.deps.trace_sink.record(
                run_id=answer.run_id,
                role=answer.role,
                channel=channel,
                question=question,
                answer=answer,
                trace=trace,
                llm_log=llm_log,
            )
        if self.deps.conversations is not None and conversation_id:
            ConversationService(self.deps.conversations, clock=self.deps.clock).record(
                conversation_id,
                question=question,
                answer=answer,
                role=answer.role,
                channel=channel,
            )
        self.deps.audit.append(
            ACTOR,
            "query.answered",
            None,
            {
                "role": answer.role.value,
                "status": answer.status.value,
                "question_hash": _question_hash(question),
                "trace_id": answer.trace_id,
                "leak": answer.leak_blocked,
            },
        )


__all__ = ["RagRunner"]
