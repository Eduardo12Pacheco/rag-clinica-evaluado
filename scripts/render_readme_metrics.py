#!/usr/bin/env python
"""Render the README metrics block from committed JSON (T12 stub; completed in T23).

The full generator lands with the README work. This stub already fails loudly
when a metric file is missing so the docs pipeline cannot silently publish
numbers that were never produced by a committed command.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

DEFAULT_REPORT = Path("evals/results/eval.fake.json")


def main(argv: list[str] | None = None) -> int:
    """Print the fake-model summary table or fail when the report is missing."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--report", type=Path, default=DEFAULT_REPORT)
    parser.add_argument("--check", action="store_true", help="Verify the report exists only.")
    args = parser.parse_args(argv)
    if not args.report.exists():
        print(f"error: missing evaluation report: {args.report}", file=sys.stderr)
        return 1
    payload = json.loads(args.report.read_text(encoding="utf-8"))
    if args.check:
        print(f"ok: {args.report}")
        return 0
    for name, summary in payload.get("metrics", {}).items():
        print(f"| {name} | {summary['mean']:.4f} |")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
