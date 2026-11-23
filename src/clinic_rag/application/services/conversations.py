"""Conversation history and redacted turn persistence (D13, D22)."""

from __future__ import annotations

from clinic_rag.application.ports import (
    ClockPort,
    ConversationStorePort,
    ConversationTurn,
)
from clinic_rag.domain.models import Answer, Role
from clinic_rag.domain.redact import redact
from clinic_rag.domain.time import iso_timestamp


class ConversationService:
    """Read the bounded history and append redacted question/answer pairs."""

    def __init__(self, store: ConversationStorePort, *, clock: ClockPort) -> None:
        self._store = store
        self._clock = clock

    def history(self, conversation_id: str, n: int = 3) -> list[ConversationTurn]:
        """Return the last ``n`` turns in chronological order."""
        return self._store.history(conversation_id, n)

    def record(
        self,
        conversation_id: str,
        *,
        question: str,
        answer: Answer,
        role: Role,
        channel: str = "sdk",
    ) -> ConversationTurn:
        """Append one redacted turn, numbering it after the existing ones."""
        previous = self._store.history(conversation_id, 1)
        idx = previous[-1].idx + 1 if previous else 0
        turn = ConversationTurn(
            idx=idx,
            question_redacted=redact(question),
            answer_redacted=redact(answer.text),
            status=answer.status.value,
            trace_id=answer.trace_id,
            created_at=iso_timestamp(self._clock.now()),
        )
        self._store.append_turn(conversation_id, turn, role=role, channel=channel)
        return turn


__all__ = ["ConversationService"]
