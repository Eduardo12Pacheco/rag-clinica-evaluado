"""Build the PyInstaller onedir bundle and its deterministic archive (S62, D37).

Usage::

    uv run --group build python scripts/build_bundle.py --version 0.1.0

The script refuses to cross-build: ``--os`` must match the host. CI runs it on
each matrix runner, so Windows and macOS artifacts are produced there (T22).
"""

from __future__ import annotations

import argparse
import gzip
import hashlib
import importlib.util
import os
import platform
import subprocess
import sys
import tarfile
import time
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
UI_INDEX = PROJECT_ROOT / "src" / "clinic_rag" / "web" / "static" / "index.html"
SPEC = PROJECT_ROOT / "packaging" / "clinic-rag.spec"
BUNDLE_NAME = "clinic-rag"

PLATFORM_SLUGS = {"linux": "linux-x64", "windows": "windows-x64", "macos": "macos-arm64"}


def host_os() -> str:
    """Return the normalised host operating system."""
    if sys.platform.startswith("win"):
        return "windows"
    if sys.platform == "darwin":
        return "macos"
    return "linux"


def archive_name(version: str, target_os: str) -> str:
    """Return the release archive name for a version and target OS (D37)."""
    suffix = ".zip" if target_os == "windows" else ".tar.gz"
    return f"rag-clinica-evaluado-{version}-{PLATFORM_SLUGS[target_os]}{suffix}"


def _ui_build() -> None:
    if UI_INDEX.is_file():
        return
    print("UI build missing; running `clinic-rag ui build`…")
    result = subprocess.run(
        [sys.executable, "-m", "clinic_rag", "ui", "build"], cwd=PROJECT_ROOT, check=False
    )
    if result.returncode != 0 or not UI_INDEX.is_file():
        raise SystemExit("error: the web UI is not built; run `clinic-rag ui build` first")


def _run_pyinstaller(dist: Path, work: Path) -> None:
    if importlib.util.find_spec("PyInstaller") is None:  # pragma: no cover - build env
        raise SystemExit("error: PyInstaller is not installed; run `uv sync --group build` first")
    command = [
        sys.executable,
        "-m",
        "PyInstaller",
        str(SPEC),
        "--noconfirm",
        "--distpath",
        str(dist),
        "--workpath",
        str(work),
    ]
    print("running:", " ".join(command))
    result = subprocess.run(command, cwd=PROJECT_ROOT, check=False)
    if result.returncode != 0:
        raise SystemExit(f"error: PyInstaller failed with exit code {result.returncode}")
    executable_name = f"{BUNDLE_NAME}.exe" if host_os() == "windows" else BUNDLE_NAME
    executable = dist / BUNDLE_NAME / executable_name
    if not executable.is_file():
        raise SystemExit(f"error: expected bundle executable at {executable}")


def _bundle_files(bundle: Path) -> list[tuple[Path, str]]:
    entries: list[tuple[Path, str]] = []
    for root, dirs, files in os.walk(bundle):
        dirs.sort()
        for name in sorted(files):
            path = Path(root) / name
            entries.append((path, path.relative_to(bundle).as_posix()))
    return entries


def _write_tar_gz(bundle: Path, destination: Path) -> None:
    with (
        destination.open("wb") as raw,
        gzip.GzipFile(filename="", mode="wb", fileobj=raw, mtime=0) as compressed,
        tarfile.open(fileobj=compressed, mode="w") as archive,
    ):
        for path, relative in _bundle_files(bundle):
            info = tarfile.TarInfo(f"{BUNDLE_NAME}/{relative}")
            info.size = path.stat().st_size
            info.mtime = 0
            info.uid = 0
            info.gid = 0
            info.uname = ""
            info.gname = ""
            info.mode = 0o755 if os.access(path, os.X_OK) else 0o644
            with path.open("rb") as handle:
                archive.addfile(info, handle)


def _write_zip(bundle: Path, destination: Path) -> None:
    with zipfile.ZipFile(destination, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path, relative in _bundle_files(bundle):
            info = zipfile.ZipInfo(f"{BUNDLE_NAME}/{relative}", date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if os.access(path, os.X_OK) else 0o644) << 16
            archive.writestr(info, path.read_bytes())


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def _update_checksums(output: Path, archive: Path, digest: str) -> None:
    checksums = output / "SHA256SUMS"
    lines: list[str] = []
    if checksums.is_file():
        lines = [
            line
            for line in checksums.read_text(encoding="utf-8").splitlines()
            if line and not line.endswith(f"  {archive.name}")
        ]
    lines.append(f"{digest}  {archive.name}")
    checksums.write_text("\n".join(sorted(lines)) + "\n", encoding="utf-8")
    (output / f"{archive.name}.sha256").write_text(f"{digest}  {archive.name}\n", encoding="utf-8")


def build(version: str, target_os: str, output: Path, work: Path) -> Path:
    """Build the onedir bundle and return the archive path."""
    if target_os != host_os():
        raise SystemExit(
            f"error: cannot cross-build {target_os} on {platform.system()}; "
            "use the CI binary-smoke matrix (T22)"
        )
    _ui_build()
    output.mkdir(parents=True, exist_ok=True)
    work.mkdir(parents=True, exist_ok=True)
    _run_pyinstaller(output, work)
    bundle = output / BUNDLE_NAME
    archive = output / archive_name(version, target_os)
    if archive.exists():
        archive.unlink()
    if target_os == "windows":
        _write_zip(bundle, archive)
    else:
        _write_tar_gz(bundle, archive)
    digest = _sha256(archive)
    _update_checksums(output, archive, digest)
    print(f"archive: {archive} ({archive.stat().st_size} bytes)")
    print(f"sha256: {digest}")
    print(f"SHA256SUMS: {output / 'SHA256SUMS'}")
    return archive


def main(argv: list[str] | None = None) -> int:
    """Parse arguments, build and report the archive."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True, help="Release version, for example 0.1.0")
    parser.add_argument(
        "--os",
        choices=sorted(PLATFORM_SLUGS),
        default=host_os(),
        help="Target operating system (must match the host).",
    )
    parser.add_argument("--dist", type=Path, default=PROJECT_ROOT / "dist")
    parser.add_argument("--work", type=Path, default=PROJECT_ROOT / "build")
    args = parser.parse_args(argv)
    started = time.perf_counter()
    archive = build(args.version, args.os, args.dist, args.work)
    elapsed = time.perf_counter() - started
    print(f"build time: {elapsed:.1f}s")
    return 0 if archive.is_file() else 1


if __name__ == "__main__":  # pragma: no cover - script entry point
    raise SystemExit(main())
