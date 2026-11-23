"""Shared pytest configuration and Hypothesis profiles."""

from __future__ import annotations

import os
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from hypothesis import HealthCheck, settings

_TESTS_DIR = Path(__file__).resolve().parent
if str(_TESTS_DIR) not in sys.path:
    sys.path.insert(0, str(_TESTS_DIR))

settings.register_profile(
    "ci",
    max_examples=200,
    derandomize=True,
    deadline=None,
    suppress_health_check=[HealthCheck.too_slow],
)
settings.register_profile("dev", max_examples=50, deadline=None)
settings.load_profile("ci" if os.getenv("CI") else "dev")


@pytest.fixture
def tmp_home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Isolate ``CLINIC_HOME`` so tests never touch the real data directory."""
    monkeypatch.setenv("CLINIC_HOME", str(tmp_path))
    return tmp_path


@pytest.fixture
def retrieval_harness(tmp_path: Path) -> Iterator[object]:
    """A seeded 16-document index wired into the retrieval service."""
    from support.harness import build_retrieval_harness  # noqa: PLC0415 - tests dir

    harness = build_retrieval_harness(tmp_path)
    try:
        yield harness
    finally:
        harness.engine.dispose()
