"""Smoke-test a built ``clinic-rag`` bundle (S62, D37, T21).

Runs the four frozen-app smoke commands against an isolated temporary home:
``version``, ``doctor --offline``, ``chat --script … --fake`` and
``mcp serve --selftest``. The home is seeded first. A JSON summary is printed
with ``--json``; any failure exits 1.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_SCRIPT = PROJECT_ROOT / "tests" / "fixtures" / "smoke.txt"
TIMEOUT_S = 300


@dataclass
class CommandResult:
    """One smoke command outcome."""

    name: str
    command: list[str]
    exit_code: int
    duration_ms: int
    stdout: str
    stderr: str
    ok: bool = False
    detail: str = ""


def resolve_executable(path: Path) -> Path:
    """Accept either the onedir folder or its executable."""
    if path.is_dir():
        candidate = path / "clinic-rag"
        if candidate.is_file():
            return candidate
        if os.name == "nt":
            candidate = path / "clinic-rag.exe"
            if candidate.is_file():
                return candidate
    return path


def _run(name: str, command: list[str], *, env: dict[str, str], cwd: Path) -> CommandResult:
    started = time.perf_counter()
    completed = subprocess.run(
        command,
        cwd=cwd,
        env=env,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=TIMEOUT_S,
        check=False,
    )
    duration = int((time.perf_counter() - started) * 1000)
    return CommandResult(
        name=name,
        command=command,
        exit_code=completed.returncode,
        duration_ms=duration,
        stdout=completed.stdout,
        stderr=completed.stderr,
        ok=completed.returncode == 0,
    )


def _json_document(text: str) -> dict[str, object]:
    for line in reversed(text.splitlines()):
        stripped = line.strip()
        if stripped.startswith("{"):
            loaded = json.loads(stripped)
            if isinstance(loaded, dict):
                return loaded
    raise ValueError("no JSON document on stdout")


def smoke(
    executable: Path,
    *,
    script: Path,
    expect_frozen: bool = True,
    expect_version: str | None = None,
) -> dict[str, object]:
    """Run the smoke commands and return the machine-readable summary."""
    executable = resolve_executable(executable)
    if not executable.is_file():
        raise SystemExit(f"error: executable not found: {executable}")
    if not script.is_file():
        raise SystemExit(f"error: smoke script not found: {script}")
    home = Path(tempfile.mkdtemp(prefix="clinic-rag-smoke-"))
    env = {**os.environ, "CLINIC_HOME": str(home), "CLINIC_FAKE": "1"}
    base = [str(executable), "--fake", "--home", str(home)]
    results: list[CommandResult] = []

    seeded = _run("seed", [*base, "seed"], env=env, cwd=PROJECT_ROOT)
    results.append(seeded)

    version = _run("version", [str(executable), "version"], env=env, cwd=PROJECT_ROOT)
    version.ok = version.ok and (expect_version is None or version.stdout.strip() == expect_version)
    version.detail = "version matches" if version.ok else "unexpected version output"
    results.append(version)

    doctor = _run(
        "doctor",
        [str(executable), "--home", str(home), "--fake", "doctor", "--offline", "--json"],
        env=env,
        cwd=PROJECT_ROOT,
    )
    if doctor.ok:
        try:
            payload = _json_document(doctor.stdout)
            checks = {
                str(check["name"]): check
                for check in payload.get("checks", [])  # type: ignore[union-attr]
            }
            backend = str(checks.get("sqlite_vec", {}).get("detail", ""))
            frozen = str(checks.get("frozen", {}).get("detail", ""))
            problems: list[str] = []
            if checks.get("sqlite_vec", {}).get("status") != "ok":
                problems.append(f"sqlite_vec is {backend or 'missing'}")
            if expect_frozen and frozen != "true":
                problems.append("process is not frozen")
            doctor.detail = "; ".join(problems) or f"sqlite_vec={backend} frozen={frozen}"
            doctor.ok = not problems
        except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            doctor.ok = False
            doctor.detail = f"invalid doctor JSON: {exc}"
    results.append(doctor)

    chat = _run(
        "chat",
        [*base, "chat", "--script", str(script)],
        env=env,
        cwd=PROJECT_ROOT,
    )
    chat.detail = "two scripted answers" if chat.ok else "chat replay failed"
    results.append(chat)

    mcp = _run(
        "mcp_selftest",
        [*base, "mcp", "serve", "--selftest"],
        env=env,
        cwd=PROJECT_ROOT,
    )
    mcp.detail = "selftest listed the three tools" if mcp.ok else "MCP selftest failed"
    results.append(mcp)

    ok = all(result.ok for result in results)
    return {
        "ok": ok,
        "executable": str(executable),
        "home": str(home),
        "expect_frozen": expect_frozen,
        "commands": [
            {
                "name": result.name,
                "command": result.command,
                "exit_code": result.exit_code,
                "duration_ms": result.duration_ms,
                "ok": result.ok,
                "detail": result.detail,
                "stdout_tail": result.stdout[-500:],
                "stderr_tail": result.stderr[-500:],
            }
            for result in results
        ],
    }


def main(argv: list[str] | None = None) -> int:
    """Parse arguments, run the smoke suite and print the summary."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("executable", type=Path, help="Bundle directory or executable path")
    parser.add_argument("--script", type=Path, default=DEFAULT_SCRIPT)
    parser.add_argument("--expect-version", default=None)
    parser.add_argument(
        "--allow-unfrozen",
        action="store_true",
        help="Do not require the frozen doctor check (for local script testing).",
    )
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)
    try:
        summary = smoke(
            args.executable,
            script=args.script,
            expect_frozen=not args.allow_unfrozen,
            expect_version=args.expect_version,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(summary, ensure_ascii=False))
    else:
        for item in summary["commands"]:  # type: ignore[union-attr]
            status = "ok" if item["ok"] else "FAIL"
            print(f"{item['name']}: {status} ({item['duration_ms']} ms) — {item['detail']}")
        print("smoke: " + ("ok" if summary["ok"] else "failed"))
    return 0 if summary["ok"] else 1


if __name__ == "__main__":  # pragma: no cover - script entry point
    raise SystemExit(main())
