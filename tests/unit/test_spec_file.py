"""The PyInstaller spec, entry point and bundle script match D37 (T21)."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import ModuleType

import pytest

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "packaging" / "clinic-rag.spec"
ENTRY = ROOT / "packaging" / "entry.py"
BUILD_SCRIPT = ROOT / "scripts" / "build_bundle.py"


def _load_build_module() -> ModuleType:
    spec = importlib.util.spec_from_file_location("build_bundle_for_tests", BUILD_SCRIPT)
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    sys.modules.setdefault("build_bundle_for_tests", module)
    spec.loader.exec_module(module)
    return module


def test_spec_is_onedir_console_with_name_and_no_upx() -> None:
    text = SPEC.read_text(encoding="utf-8")

    assert 'name="clinic-rag"' in text
    assert "console=True" in text
    assert "upx=False" in text
    assert "COLLECT(" in text
    assert "exclude_binaries=True" in text


def test_spec_ships_ui_sample_data_and_migrations_as_files() -> None:
    text = SPEC.read_text(encoding="utf-8")

    assert '"web/static/**"' in text
    assert '"sample_data/**"' in text
    assert "include_py_files=True" in text
    assert '"adapters/**/migrations/**"' in text
    assert 'f"vec0{suffix}"' in text
    assert 'binaries.append((str(candidate), "sqlite_vec"))' in text
    assert 'collect_dynamic_libs("onnxruntime")' in text
    assert 'collect_submodules("clinic_rag.adapters")' in text


def test_spec_declares_required_hidden_imports() -> None:
    text = SPEC.read_text(encoding="utf-8")

    for module in (
        "uvicorn.loops.auto",
        "uvicorn.protocols.http.auto",
        "sqlalchemy.dialects.sqlite",
        "langgraph.checkpoint.sqlite",
        "aiosqlite",
        "argon2",
        "mcp.server.mcpserver",
    ):
        assert f'"{module}"' in text, module


def test_entry_point_freezes_multiprocessing_and_calls_the_cli() -> None:
    text = ENTRY.read_text(encoding="utf-8")

    assert "multiprocessing.freeze_support()" in text
    assert "from clinic_rag.adapters.cli.main import app" in text
    assert "app()" in text


def test_archive_names_follow_the_release_contract() -> None:
    module = _load_build_module()

    assert module.archive_name("0.1.0", "linux") == "rag-clinica-evaluado-0.1.0-linux-x64.tar.gz"
    assert module.archive_name("0.1.0", "macos") == "rag-clinica-evaluado-0.1.0-macos-arm64.tar.gz"
    assert module.archive_name("0.1.0", "windows") == "rag-clinica-evaluado-0.1.0-windows-x64.zip"


def test_build_refuses_to_cross_build(monkeypatch: pytest.MonkeyPatch) -> None:
    module = _load_build_module()
    monkeypatch.setattr(module, "host_os", lambda: "linux")

    with pytest.raises(SystemExit, match="cross-build"):
        module.build("0.1.0", "windows", ROOT / "dist", ROOT / "build")
