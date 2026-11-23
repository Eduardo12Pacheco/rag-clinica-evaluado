"""Timestamp rendering shared by adapters and the ingestion service (D22, D43)."""

from __future__ import annotations

from datetime import UTC, datetime


def iso_timestamp(moment: datetime) -> str:
    """Render a timezone-aware datetime as UTC ISO-8601 with milliseconds."""
    return moment.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


__all__ = ["iso_timestamp"]
