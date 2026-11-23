"""Verify the third-party inventory against ``uv.lock`` (S70, T21).

The committed Spanish inventory (``docs/THIRD_PARTY.md``) must name every
runtime package of the lockfile with its exact version and license, and no
distributed runtime package may be GPL/AGPL/LGPL (PyInstaller is the documented
build-tool exception; it is not part of the runtime closure anyway).
"""

from __future__ import annotations

import argparse
import importlib.metadata
import re
import sys
import tomllib
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_LOCK = PROJECT_ROOT / "uv.lock"
DEFAULT_INVENTORY = PROJECT_ROOT / "docs" / "THIRD_PARTY.md"

ROOT_PACKAGE = "rag-clinica-evaluado"
INVENTORY_COLUMNS = 3
COPYLEFT_ALLOWLIST = frozenset({"pyinstaller"})
COPYLEFT_PATTERN = re.compile(r"(?<![A-Za-z0-9])(?:A?GPL|LGPL)(?:[^A-Za-z0-9]|$)", re.IGNORECASE)

# Packages selected only for another operating system (Windows-only wheels or
# emscripten) cannot be imported here; their licenses are pinned from PyPI.
KNOWN_LICENSES: dict[str, str] = {
    "colorama": "BSD-3-Clause",
    "httpx2-jsfetch": "BSD-3-Clause",
    "pywin32": "PSF-2.0",
    "tzdata": "Apache-2.0",
}

CLASSIFIER_LICENSES: tuple[tuple[str, str], ...] = (
    ("MIT License", "MIT"),
    ("Apache Software License", "Apache-2.0"),
    ("BSD License", "BSD-3-Clause"),
    ("Python Software Foundation License", "PSF-2.0"),
    ("Mozilla Public License 2.0", "MPL-2.0"),
    ("ISC License", "ISC"),
)


class InventoryError(RuntimeError):
    """Raised when the inventory is missing or cannot be parsed."""


@dataclass
class CheckReport:
    """Result of one inventory verification."""

    runtime_packages: dict[str, str] = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        """Return whether every check passed."""
        return not self.errors


def normalise(name: str) -> str:
    """Normalise a distribution name for comparisons."""
    return name.strip().strip("`").lower().replace("_", "-")


def load_runtime_packages(lock_path: Path = DEFAULT_LOCK) -> dict[str, str]:
    """Return the non-dev runtime closure of the root package, name → version."""
    data = tomllib.loads(lock_path.read_text(encoding="utf-8"))
    packages = {package["name"]: package for package in data.get("package", [])}
    if ROOT_PACKAGE not in packages:
        raise InventoryError(f"{lock_path} does not contain {ROOT_PACKAGE}")
    root = packages[ROOT_PACKAGE]
    pending: deque[str] = deque()
    for dependency in root.get("dependencies", []):
        pending.append(dependency["name"])
    for extra in root.get("optional-dependencies", {}).values():
        for dependency in extra:
            pending.append(dependency["name"])
    closure: dict[str, str] = {}
    while pending:
        name = pending.popleft()
        if name in closure:
            continue
        package = packages.get(name)
        if package is None:
            raise InventoryError(f"runtime dependency {name} is missing from the lockfile")
        closure[name] = str(package["version"])
        for dependency in package.get("dependencies", []):
            pending.append(dependency["name"])
    return closure


def _license_from_classifiers(classifiers: list[str]) -> str | None:
    for classifier in classifiers:
        for needle, license_id in CLASSIFIER_LICENSES:
            if needle in classifier:
                return license_id
    return None


def license_for(name: str) -> str:
    """Return a short license identifier from installed metadata or a pinned fallback."""
    pinned = KNOWN_LICENSES.get(normalise(name))
    if pinned is not None:
        # Platform-only wheels differ between runners; keep CI deterministic.
        return pinned
    try:
        metadata = importlib.metadata.metadata(name)
    except importlib.metadata.PackageNotFoundError as exc:
        fallback = KNOWN_LICENSES.get(normalise(name))
        if fallback is None:
            raise InventoryError(
                f"license unknown for {name} (not installed and no fallback)"
            ) from exc
        return fallback
    expression = (metadata.get("License-Expression") or "").strip()
    if expression:
        return expression
    raw = (metadata.get("License") or "").strip()
    first_line = next((line.strip() for line in raw.splitlines() if line.strip()), "")
    if first_line and first_line.upper() != "UNKNOWN":
        return first_line
    classifiers = list(metadata.get_all("Classifier") or [])
    classifier_license = _license_from_classifiers(classifiers)
    if classifier_license:
        return classifier_license
    fallback = KNOWN_LICENSES.get(normalise(name))
    if fallback:
        return fallback
    raise InventoryError(f"license unknown for {name}")


def is_copyleft(license_text: str) -> bool:
    """Return whether a license string mentions GPL, AGPL or LGPL."""
    return bool(COPYLEFT_PATTERN.search(license_text))


def read_inventory(path: Path = DEFAULT_INVENTORY) -> dict[str, dict[str, str]]:
    """Parse the markdown inventory tables into component → {version, license}."""
    if not path.is_file():
        raise InventoryError(f"inventory not found: {path}")
    rows: dict[str, dict[str, str]] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        stripped = line.strip()
        if not stripped.startswith("|") or not stripped.endswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if len(cells) < INVENTORY_COLUMNS:
            continue
        if all(set(cell) <= set("-: ") for cell in cells):
            continue
        component = normalise(cells[0])
        if not component or component in {"componente", "component"}:
            continue
        rows[component] = {
            "version": cells[1].strip("`").strip(),
            "license": cells[2].strip("`").strip(),
        }
    return rows


def check(
    lock_path: Path = DEFAULT_LOCK,
    inventory_path: Path = DEFAULT_INVENTORY,
) -> CheckReport:
    """Cross-check the lockfile runtime closure against the committed inventory."""
    report = CheckReport()
    try:
        runtime = load_runtime_packages(lock_path)
        inventory = read_inventory(inventory_path)
    except InventoryError as exc:
        report.errors.append(str(exc))
        return report
    report.runtime_packages = runtime
    for name, version in sorted(runtime.items()):
        row = inventory.get(normalise(name))
        if row is None:
            report.errors.append(f"{name} {version} is missing from the inventory")
            continue
        if row["version"] != version:
            report.errors.append(
                f"{name} version mismatch: lockfile has {version}, inventory has {row['version']}"
            )
        try:
            actual_license = license_for(name)
        except InventoryError as exc:
            report.errors.append(str(exc))
            continue
        row_license = row["license"]
        if is_copyleft(row_license) and normalise(name) not in COPYLEFT_ALLOWLIST:
            report.errors.append(f"{name} uses a copyleft license: {row_license}")
        row_upper = row_license.upper()
        actual_upper = actual_license.upper()
        # Accept an exact identifier or a documented compound expression that
        # contains the metadata identifier (for example numpy's SPDX set).
        if actual_upper not in row_upper and row_upper not in actual_upper:
            report.errors.append(
                f"{name} license mismatch: metadata has {actual_license}, "
                f"inventory has {row_license}"
            )
    for component, row in sorted(inventory.items()):
        if component in COPYLEFT_ALLOWLIST:
            continue
        if is_copyleft(row["license"]):
            report.errors.append(f"{component} uses a copyleft license: {row['license']}")
    return report


def main(argv: list[str] | None = None) -> int:
    """Run the verification and print a short summary."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--lock", type=Path, default=DEFAULT_LOCK)
    parser.add_argument("--inventory", type=Path, default=DEFAULT_INVENTORY)
    args = parser.parse_args(argv)
    report = check(args.lock, args.inventory)
    if report.errors:
        for error in report.errors:
            print(f"third-party: {error}", file=sys.stderr)
        return 1
    print(f"third-party: ok ({len(report.runtime_packages)} runtime packages)")
    return 0


if __name__ == "__main__":  # pragma: no cover - script entry point
    raise SystemExit(main())
