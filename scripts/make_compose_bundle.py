"""Assemble the Docker Compose release bundle (S64, D39, T22).

Usage::

    uv run python scripts/make_compose_bundle.py --version 0.1.0

The bundle contains the three compose files, the app Dockerfile, its entrypoint,
the example environment file, the README and the built wheel. The zip is
deterministic (sorted entries, fixed timestamp, uid/gid 0).
"""

from __future__ import annotations

import argparse
import hashlib
import zipfile
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
COMPOSE_DIR = PROJECT_ROOT / "packaging" / "compose"
BUNDLE_FILES = (
    "docker-compose.yml",
    "docker-compose.gpu.yml",
    "docker-compose.fake.yml",
    "Dockerfile",
    "entrypoint.sh",
    ".env.example",
    "README.md",
)
FIXED_DATE = (1980, 1, 1, 0, 0, 0)


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def find_wheel(dist: Path, version: str, explicit: Path | None = None) -> Path:
    """Return the built distribution wheel for ``version``."""
    if explicit is not None:
        if not explicit.is_file():
            raise SystemExit(f"error: wheel not found: {explicit}")
        return explicit
    candidates = sorted(dist.glob(f"rag_clinica_evaluado-{version}-*.whl"))
    if not candidates:
        candidates = sorted(dist.glob("rag_clinica_evaluado-*.whl"))
    if not candidates:
        raise SystemExit(
            f"error: no wheel in {dist}; run `uv build` before assembling the compose bundle"
        )
    return candidates[-1]


def _write_entry(archive: zipfile.ZipFile, name: str, data: bytes, mode: int) -> None:
    info = zipfile.ZipInfo(name, date_time=FIXED_DATE)
    info.compress_type = zipfile.ZIP_DEFLATED
    info.external_attr = mode << 16
    archive.writestr(info, data)


def build(version: str, dist: Path, out: Path, wheel: Path | None = None) -> Path:
    """Write the compose zip and return its path."""
    wheel_path = find_wheel(dist, version, wheel)
    missing = [name for name in BUNDLE_FILES if not (COMPOSE_DIR / name).is_file()]
    if missing:
        raise SystemExit(f"error: missing compose files: {', '.join(missing)}")
    out.mkdir(parents=True, exist_ok=True)
    archive_path = out / f"rag-clinica-evaluado-compose-{version}.zip"
    prefix = f"rag-clinica-evaluado-compose-{version}"
    with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for name in BUNDLE_FILES:
            path = COMPOSE_DIR / name
            mode = 0o755 if name == "entrypoint.sh" else 0o644
            _write_entry(archive, f"{prefix}/{name}", path.read_bytes(), mode)
        _write_entry(archive, f"{prefix}/{wheel_path.name}", wheel_path.read_bytes(), 0o644)
    digest = _sha256(archive_path)
    (out / f"{archive_path.name}.sha256").write_text(
        f"{digest}  {archive_path.name}\n", encoding="utf-8"
    )
    print(f"compose bundle: {archive_path} ({archive_path.stat().st_size} bytes)")
    print(f"wheel: {wheel_path.name}")
    print(f"sha256: {digest}")
    return archive_path


def main(argv: list[str] | None = None) -> int:
    """Parse arguments and assemble the bundle."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--version", required=True, help="Release version, for example 0.1.0")
    parser.add_argument("--dist", type=Path, default=PROJECT_ROOT / "dist", help="Wheel directory")
    parser.add_argument("--out", type=Path, default=PROJECT_ROOT / "dist", help="Output directory")
    parser.add_argument("--wheel", type=Path, default=None, help="Explicit wheel path")
    args = parser.parse_args(argv)
    archive = build(args.version, args.dist, args.out, args.wheel)
    return 0 if archive.is_file() else 1


if __name__ == "__main__":  # pragma: no cover - script entry point
    raise SystemExit(main())
