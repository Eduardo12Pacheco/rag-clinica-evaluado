"""Unit tests for the deterministic and stepping clocks (D43)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from clinic_rag.adapters.storage.clock import SteppingClock


def test_stepping_clock_advances_by_the_fixed_step() -> None:
    start = datetime(2026, 12, 1, 12, 0, tzinfo=UTC)
    clock = SteppingClock(start, timedelta(minutes=2))

    assert clock.now() == start
    assert clock.now() == start + timedelta(minutes=2)
    assert clock.now() == start + timedelta(minutes=4)
