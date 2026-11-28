"""UI tooling contracts: media capture is opt-in and the default e2e run is clean (T26)."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
UI = ROOT / "ui"


def _scripts() -> dict[str, str]:
    payload = json.loads((UI / "package.json").read_text(encoding="utf-8"))
    return dict(payload["scripts"])


def test_default_e2e_excludes_capture_specs() -> None:
    e2e = _scripts()["e2e"]
    assert "playwright test" in e2e
    assert "capture" not in e2e.lower()
    for project in ("readonly", "behavior", "mutating"):
        assert f"--project={project}" in e2e


def test_capture_script_is_an_explicit_opt_in() -> None:
    scripts = _scripts()
    assert "capture" in scripts, "package.json must expose an explicit `capture` script"
    capture = scripts["capture"]
    assert "playwright test" in capture
    assert "--project=capture" in capture


def test_capture_spec_title_carries_the_tag() -> None:
    spec = (UI / "e2e" / "capture.spec.ts").read_text(encoding="utf-8")
    assert "@capture" in spec


def test_capture_media_uses_the_opt_in_script() -> None:
    script = (ROOT / "scripts" / "capture_media.py").read_text(encoding="utf-8")
    assert '"capture"' in script


def test_demo_video_is_a_dedicated_signature_flow_capture() -> None:
    spec = (UI / "e2e" / "demo.spec.ts").read_text(encoding="utf-8")
    config = (UI / "e2e" / "playwright.config.ts").read_text(encoding="utf-8")
    script = (ROOT / "scripts" / "capture_media.py").read_text(encoding="utf-8")
    assert "@capture" in spec
    assert "Fuente 1: Servicios y precios" in spec
    assert "demo-signature.webm" in spec
    assert "demo.spec.ts" in config
    assert "demo-signature.webm" in script


def test_capture_spec_records_the_open_citation_drawer() -> None:
    spec = (UI / "e2e" / "capture.spec.ts").read_text(encoding="utf-8")
    assert "playground-cita" in spec
    assert 'getByTestId("source-panel")' in spec
