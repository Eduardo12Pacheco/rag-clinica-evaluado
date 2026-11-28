"""Install ``clinic-rag`` from a file:// release with the POSIX installer (S63)."""

from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
INSTALLER = ROOT / "packaging" / "install.sh"
VERSION = "0.1.0"
ARCHIVE = f"rag-clinica-evaluado-{VERSION}-linux-x64.tar.gz"

pytestmark = [
    pytest.mark.slow,
    pytest.mark.skipif(sys.platform != "linux", reason="POSIX installer tests run on Linux"),
]


def _is_root() -> bool:
    # os.geteuid is POSIX-only and this module is collected on every platform.
    return hasattr(os, "geteuid") and os.geteuid() == 0


def _make_release(tmp_path: Path) -> Path:
    release = tmp_path / "release"
    bundle = release / "clinic-rag"
    bundle.mkdir(parents=True)
    binary = bundle / "clinic-rag"
    binary.write_text("#!/bin/sh\necho 0.1.0\n", encoding="utf-8")
    binary.chmod(0o755)
    archive = release / ARCHIVE
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(bundle, arcname="clinic-rag")
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    (release / "SHA256SUMS").write_text(f"{digest}  {ARCHIVE}\n", encoding="utf-8")
    return release


def _env(home: Path, release: Path) -> dict[str, str]:
    return {
        **os.environ,
        "HOME": str(home),
        "CLINIC_INSTALL_BASE_URL": release.as_uri(),
    }


def _run(
    home: Path, release: Path, *args: str, check: bool = False
) -> subprocess.CompletedProcess[str]:
    shell = shutil.which("sh")
    assert shell is not None
    return subprocess.run(  # noqa: S603 - fixed installer argv
        [shell, str(INSTALLER), "--version", VERSION, *args],
        cwd=ROOT,
        env=_env(home, release),
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=check,
    )


def test_install_then_launcher_then_idempotent_then_uninstall(tmp_path: Path) -> None:
    release = _make_release(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    prefix = tmp_path / "install"

    installed = _run(home, release, "--prefix", str(prefix), "--yes")
    assert installed.returncode == 0, installed.stdout + installed.stderr
    launcher = home / ".local" / "bin" / "clinic-rag"
    assert launcher.is_file()
    assert (prefix / "current").is_symlink()

    version = subprocess.run(  # noqa: S603 - fixed launcher path
        [str(launcher)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert version.returncode == 0
    assert version.stdout.strip() == VERSION

    again = _run(home, release, "--prefix", str(prefix), "--yes")
    assert again.returncode == 0, again.stdout + again.stderr
    assert "already installed" in again.stdout

    checked = _run(home, release, "--prefix", str(prefix), "--check")
    assert checked.returncode == 0, checked.stdout + checked.stderr

    preserved = prefix / "clinic.db"
    preserved.write_text("synthetic", encoding="utf-8")
    removed = _run(home, release, "--prefix", str(prefix), "--uninstall")
    assert removed.returncode == 0, removed.stdout + removed.stderr
    assert not launcher.exists()
    assert not (prefix / "current").exists()
    assert preserved.is_file()


def test_tampered_archive_is_rejected(tmp_path: Path) -> None:
    release = _make_release(tmp_path)
    archive = release / ARCHIVE
    archive.write_bytes(archive.read_bytes() + b"tampered")
    home = tmp_path / "home"
    home.mkdir()

    result = _run(home, release, "--prefix", str(tmp_path / "install"), "--yes")

    assert result.returncode != 0
    assert "checksum" in (result.stdout + result.stderr).lower()


@pytest.mark.skipif(_is_root(), reason="root can write to a read-only prefix")
def test_check_fails_when_prefix_is_unwritable(tmp_path: Path) -> None:
    release = _make_release(tmp_path)
    home = tmp_path / "home"
    home.mkdir()
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o500)
    try:
        result = _run(home, release, "--prefix", str(locked), "--check")
    finally:
        locked.chmod(0o700)
    assert result.returncode != 0


def test_shellcheck_is_clean() -> None:
    shellcheck = shutil.which("shellcheck")
    if shellcheck is None:
        pytest.skip("shellcheck is not installed")
    result = subprocess.run(  # noqa: S603 - fixed tool argv
        [shellcheck, "-x", str(INSTALLER)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def _pwsh() -> str | None:
    """Return a working pwsh executable (mise shims may lack a default version)."""
    candidate = shutil.which("pwsh")
    candidates = [candidate] if candidate else []
    installs = Path.home() / ".local" / "share" / "mise" / "installs" / "powershell"
    candidates.extend(sorted(installs.glob("*/pwsh"), reverse=True))
    for path in candidates:
        if path is None:
            continue
        probe = subprocess.run(  # noqa: S603 - fixed tool argv
            [str(path), "-NoProfile", "-NonInteractive", "-Command", "exit 0"],
            capture_output=True,
            check=False,
        )
        if probe.returncode == 0:
            return str(path)
    return None


def test_powershell_installer_parses() -> None:
    pwsh = _pwsh()
    if pwsh is None:
        pytest.skip("pwsh is not installed")
    script = ROOT / "packaging" / "install.ps1"
    command = (
        "$errors = $null; "
        f"[System.Management.Automation.Language.Parser]::ParseFile('{script}', "
        "[ref]$null, [ref]$errors) | Out-Null; "
        "if ($errors.Count -gt 0) { $errors | ForEach-Object { Write-Error $_ }; exit 1 }"
    )
    result = subprocess.run(  # noqa: S603 - fixed tool argv
        [pwsh, "-NoProfile", "-NonInteractive", "-Command", command],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert result.returncode == 0, result.stdout + result.stderr
