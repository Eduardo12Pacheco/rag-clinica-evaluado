"""Capture the README screenshots and the demo GIF from the real fake-mode UI (T19).

Runs the Playwright capture spec (which boots ``clinic-rag serve --fake`` with a
seeded temporary home), verifies the 16 screenshots at 2880x1800 and converts the
recorded demo video to ``docs/assets/demo.gif`` (<= 30 s, <= 6 MB). If ffmpeg is
unavailable it falls back to Pillow with a small frame set.
"""

from __future__ import annotations

import argparse
import shutil
import subprocess
import sys
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
UI_ROOT = REPO_ROOT / "ui"
SHOTS = REPO_ROOT / "docs" / "assets" / "screenshots"
VIDEO = UI_ROOT / "test-results" / "capture-demo.webm"
GIF = REPO_ROOT / "docs" / "assets" / "demo.gif"
SCREENS = (
    "login",
    "playground",
    "documentos",
    "experimentos",
    "auditoria",
    "trazas",
    "evaluacion",
    "ajustes",
)
THEMES = ("light", "dark")
EXPECTED_SIZE = (2880, 1800)
MAX_GIF_BYTES = 6 * 1024 * 1024


def run_capture() -> None:
    command = [
        "pnpm",
        "exec",
        "playwright",
        "test",
        "--config",
        "e2e/playwright.config.ts",
        "e2e/capture.spec.ts",
        "--project=readonly",
    ]
    subprocess.run(command, cwd=UI_ROOT, check=True)


def verify_screenshots() -> list[Path]:
    missing = [
        f"{screen}-{theme}"
        for screen in SCREENS
        for theme in THEMES
        if not (SHOTS / f"{screen}-{theme}.png").is_file()
    ]
    if missing:
        raise SystemExit(f"missing screenshots: {', '.join(missing)}")
    files = [SHOTS / f"{screen}-{theme}.png" for screen in SCREENS for theme in THEMES]
    for path in files:
        with Image.open(path) as image:
            if image.size != EXPECTED_SIZE:
                raise SystemExit(f"{path.name} has size {image.size}, expected {EXPECTED_SIZE}")
    return files


def ffmpeg_gif() -> None:
    if not VIDEO.is_file():
        raise SystemExit(f"missing recorded video {VIDEO}")
    attempts = [
        ("8", "960", "128"),
        ("6", "800", "96"),
        ("4", "720", "64"),
    ]
    for fps, width, colors in attempts:
        filters = (
            f"fps={fps},scale={width}:-1:flags=lanczos,"
            f"split[s0][s1];[s0]palettegen=max_colors={colors}[p];"
            "[s1][p]paletteuse"
        )
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-loglevel",
                "error",
                "-i",
                str(VIDEO),
                "-t",
                "30",
                "-vf",
                filters,
                "-loop",
                "0",
                str(GIF),
            ],
            check=True,
        )
        if GIF.stat().st_size <= MAX_GIF_BYTES:
            return
    raise SystemExit(f"{GIF} is larger than {MAX_GIF_BYTES} bytes")


def pillow_gif(files: list[Path]) -> None:
    frames = [Image.open(path).convert("P", palette=Image.Palette.ADAPTIVE) for path in files[:14]]
    if not frames:
        raise SystemExit("no frames available for the GIF fallback")
    scaled = [frame.resize((960, 600)) for frame in frames]
    scaled[0].save(
        GIF,
        save_all=True,
        append_images=scaled[1:],
        duration=2000,
        loop=0,
        optimize=True,
    )
    if GIF.stat().st_size > MAX_GIF_BYTES:
        raise SystemExit(f"{GIF} is larger than {MAX_GIF_BYTES} bytes")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--skip-capture", action="store_true", help="only rebuild the GIF")
    args = parser.parse_args()
    if not args.skip_capture:
        run_capture()
    files = verify_screenshots()
    if shutil.which("ffmpeg") is not None and VIDEO.is_file():
        ffmpeg_gif()
    else:
        pillow_gif(files)
    print(f"captured {len(files)} screenshots at {EXPECTED_SIZE[0]}x{EXPECTED_SIZE[1]}")
    print(f"demo gif: {GIF} ({GIF.stat().st_size / 1024 / 1024:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
