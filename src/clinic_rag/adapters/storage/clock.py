"""Clock adapters used by storage repositories and tests (D43)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime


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


def iso_timestamp(moment: datetime) -> str:
    """Render a timezone-aware datetime as UTC ISO-8601 with milliseconds."""
    return moment.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


__all__ = ["FrozenClock", "SystemClock", "frozen_clock", "iso_timestamp"]
