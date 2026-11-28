"""Clock adapters used by storage repositories and tests (D43)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from clinic_rag.domain.time import iso_timestamp


class SystemClock:
    """Production wall clock in UTC."""

    def now(self) -> datetime:
        """Return the current UTC time."""
        return datetime.now(UTC)


@dataclass(frozen=True)
class FrozenClock:
    """Deterministic clock for tests and the demo profile."""

    current: datetime

    def now(self) -> datetime:
        """Return the frozen instant."""
        return self.current


def frozen_clock() -> FrozenClock:
    """Return the demo clock (2026-12-01 09:00 America/Guayaquil = 14:00 UTC)."""
    return FrozenClock(datetime(2026, 12, 1, 14, 0, tzinfo=UTC))


class SteppingClock:
    """Deterministic clock that advances a fixed step on every read.

    Used by ``clinic-rag seed`` so the bundled demo documents carry plausible,
    varied ingestion times (DESIGN §10 demo realism) while remaining reproducible
    in their ordering and spacing.
    """

    def __init__(self, current: datetime, step: timedelta) -> None:
        self._current = current
        self._step = step

    def now(self) -> datetime:
        """Return the next instant of the sequence."""
        value = self._current
        self._current = self._current + self._step
        return value


__all__ = ["FrozenClock", "SteppingClock", "SystemClock", "frozen_clock", "iso_timestamp"]
