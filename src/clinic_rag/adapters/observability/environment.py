"""Collect the environment block of a measured report (T20, D30).

Only loopback Ollama probes and read-only ``nvidia-smi`` calls are made; fake
runs skip the probe so tests never depend on the network or the GPU.
"""

from __future__ import annotations

import platform
import shutil
import subprocess
from datetime import UTC, datetime

import httpx

from clinic_rag.application.environment import EnvironmentInfo
from clinic_rag.config import Settings

HTTP_OK = 200


def collect_environment(
    settings: Settings,
    *,
    profile: str,
    judge: str | None = None,
    probe_ollama: bool | None = None,
    reranker: str | None = None,
) -> EnvironmentInfo:
    """Return the portable environment block for one report."""
    real = profile == "real"
    probe = real if probe_ollama is None else probe_ollama
    ollama_version: str | None = None
    digests: dict[str, str] = {}
    if probe:
        ollama_url = settings.ollama_url.rstrip("/")
        try:
            with httpx.Client(timeout=5.0) as client:
                version = client.get(f"{ollama_url}/api/version")
                if version.status_code == HTTP_OK:
                    ollama_version = str(version.json().get("version") or "")
                tags = client.get(f"{ollama_url}/api/tags")
                if tags.status_code == HTTP_OK:
                    for model in tags.json().get("models") or []:
                        name = str(model.get("name") or "")
                        digest = str(model.get("digest") or "")
                        if name and digest:
                            digests[name] = digest
        except httpx.HTTPError:
            ollama_version = None
    return EnvironmentInfo(
        profile="real" if real else "fake",
        os=f"{platform.system()} {platform.release()}".strip(),
        platform=f"{platform.system()} {platform.machine()}".strip(),
        python=platform.python_version(),
        cpu=_cpu_name(),
        gpu=_gpu_name(),
        created_at=datetime.now(tz=UTC).isoformat(timespec="milliseconds"),
        ollama_url=settings.ollama_url if probe else None,
        ollama_version=ollama_version,
        embeddings=None if settings.fake else settings.embedding_model,
        reranker=reranker,
        judge=judge,
        model_digests=digests if probe else {},
    )


def _cpu_name() -> str:
    try:
        for line in open("/proc/cpuinfo", encoding="utf-8"):  # noqa: SIM115 - short read
            if line.lower().startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or platform.machine()


def _gpu_name() -> str | None:
    executable = shutil.which("nvidia-smi")
    if executable is None:
        return None
    try:
        result = subprocess.run(  # noqa: S603 - absolute executable and fixed args
            [
                executable,
                "--query-gpu=name,memory.total",
                "--format=csv,noheader",
            ],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    first = result.stdout.strip().splitlines()
    return first[0].strip() if first else None


__all__ = ["collect_environment"]
