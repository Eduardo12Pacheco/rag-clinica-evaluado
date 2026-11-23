# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller onedir spec for the `clinic-rag` bundle (S62, D37).

The bundle ships the built React UI, the bundled sample data, the Alembic
migrations as *files* (Alembic reads them from disk at runtime) and the
`sqlite-vec` loadable extension so vector search really works when frozen.
"""

from pathlib import Path

import sqlite_vec
from PyInstaller.utils.hooks import (
    collect_data_files,
    collect_dynamic_libs,
    collect_submodules,
)

SPEC_DIR = Path(SPECPATH)  # noqa: F821 - provided by PyInstaller when the spec runs
PROJECT_ROOT = SPEC_DIR.parent

datas = []
datas += collect_data_files("clinic_rag", includes=["sample_data/**", "web/static/**"])
datas += collect_data_files(
    "clinic_rag", include_py_files=True, includes=["adapters/**/migrations/**"]
)
datas += collect_data_files("tzdata")
datas += collect_data_files("jsonschema_specifications")
datas += collect_data_files("langchain_core")

binaries = []
binaries += collect_dynamic_libs("onnxruntime")

# `collect_dynamic_libs` only matches `lib*.so`, but sqlite-vec ships its
# extension as `vec0.so` / `vec0.dll` / `vec0.dylib`. Add it explicitly so the
# frozen app loads the real vector backend instead of the brute-force fallback.
VEC_DIR = Path(sqlite_vec.__file__).parent
for suffix in (".so", ".dll", ".dylib"):
    candidate = VEC_DIR / f"vec0{suffix}"
    if candidate.is_file():
        binaries.append((str(candidate), "sqlite_vec"))

hiddenimports = [
    "uvicorn.logging",
    "uvicorn.loops.auto",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan.on",
    "sqlalchemy.dialects.sqlite",
    "langgraph.checkpoint.sqlite",
    "aiosqlite",
    "argon2",
    "_cffi_backend",
    "mcp.server.mcpserver",
    "mcp_types",
]
hiddenimports += collect_submodules("clinic_rag.adapters")

a = Analysis(
    [str(SPEC_DIR / "entry.py")],
    pathex=[str(PROJECT_ROOT / "src")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["pytest", "hypothesis", "tkinter", "reportlab", "PIL", "docx", "python_docx"],
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="clinic-rag",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,
)
coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="clinic-rag",
)
