"""Validation tests for the Docker Compose bundle (S64, D39, T22).

Pure YAML assertions always run. When the Docker Compose CLI is available the
tests additionally validate every compose file and prove that the fake override
drops the Ollama service, so CI never downloads the real model image.
"""

from __future__ import annotations

import shutil
import subprocess
import sys
import zipfile
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
COMPOSE_DIR = ROOT / "packaging" / "compose"
BASE = COMPOSE_DIR / "docker-compose.yml"
GPU = COMPOSE_DIR / "docker-compose.gpu.yml"
FAKE = COMPOSE_DIR / "docker-compose.fake.yml"


def _load(path: Path) -> dict[str, Any]:
    # The orchestrator addition uses the Compose-specific ``!reset`` tag, which
    # PyYAML cannot express; strip the tag for the pure-YAML assertions and
    # assert the tag itself separately in ``test_fake_override_disables...``.
    text = path.read_text(encoding="utf-8").replace("!reset ", "")
    data = yaml.safe_load(text)
    assert isinstance(data, dict)
    return data


def _services(overrides: list[Path] | None = None) -> dict[str, Any]:
    merged: dict[str, Any] = {}
    for path in [BASE, *(overrides or [])]:
        data = _load(path)
        merged.update(data.get("services") or {})
    return merged


def _compose_cli() -> str | None:
    docker = shutil.which("docker")
    if docker is None:
        return None
    probe = subprocess.run(  # noqa: S603 - fixed executable, no shell
        [docker, "compose", "version"], capture_output=True, text=True, check=False
    )
    return docker if probe.returncode == 0 else None


def _compose_config(*files: Path) -> subprocess.CompletedProcess[str]:
    docker = _compose_cli()
    if docker is None:
        pytest.skip("docker compose CLI is not available")
    command = [docker, "compose"]
    for path in files:
        command.extend(["-f", str(path)])
    command.extend(["config", "--quiet"])
    return subprocess.run(  # noqa: S603 - fixed executable, no shell
        command, capture_output=True, text=True, check=False, timeout=120
    )


@pytest.fixture(scope="module")
def base() -> dict[str, Any]:
    return _load(BASE)


def test_compose_files_exist() -> None:
    for path in (BASE, GPU, FAKE, COMPOSE_DIR / "Dockerfile", COMPOSE_DIR / ".env.example"):
        assert path.is_file(), path


def test_base_compose_project_and_services(base: dict[str, Any]) -> None:
    assert base["name"] == "rag-clinica-evaluado"
    services = base["services"]
    assert set(services) == {"app", "ollama", "model-pull"}
    app = services["app"]
    assert "127.0.0.1:24000:24000" in app["ports"]
    assert app["volumes"] == ["clinic-data:/data"]
    assert app["environment"]["CLINIC_HOME"] == "/data"
    assert app["healthcheck"]["test"]
    ollama = services["ollama"]
    assert ollama["image"].startswith("ollama/ollama:0.40.17")
    assert "127.0.0.1:24010:11434" in ollama["ports"]
    assert ollama["volumes"] == ["ollama-models:/root/.ollama"]
    model_pull = services["model-pull"]
    assert model_pull["profiles"] == ["init"]
    assert "bge-m3" in str(model_pull["command"])
    assert "qwen2.5:7b-instruct" in str(model_pull["command"])
    assert model_pull["depends_on"]["ollama"]["condition"] == "service_healthy"


def test_named_volumes_are_local(base: dict[str, Any]) -> None:
    assert set(base["volumes"]) == {"clinic-data", "ollama-models"}


def test_dockerfile_installs_the_built_wheel_and_runs_unprivileged() -> None:
    text = (COMPOSE_DIR / "Dockerfile").read_text(encoding="utf-8")
    assert "FROM python:3.12-slim" in text
    assert "pip install" in text
    assert "/wheel/*.whl" in text
    assert "USER clinic" in text
    assert "CLINIC_HOME=/data" in text
    assert "ENTRYPOINT" in text


def test_env_example_documents_the_supported_overrides() -> None:
    text = (COMPOSE_DIR / ".env.example").read_text(encoding="utf-8")
    for key in (
        "CLINIC_PORT=24000",
        "CLINIC_CHAT_PROVIDER=ollama",
        "CLINIC_EMBEDDING_PROVIDER=ollama",
        "CLINIC_OLLAMA_URL=http://ollama:11434",
    ):
        assert key in text, key


def test_gpu_override_reserves_nvidia_devices() -> None:
    services = _services([GPU])
    deploy = services["ollama"]["deploy"]["resources"]["reservations"]["devices"]
    assert deploy[0]["driver"] == "nvidia"
    assert deploy[0]["capabilities"] == ["gpu"]


def test_fake_override_disables_the_real_stack() -> None:
    fake = _load(FAKE)
    app = fake["services"]["app"]
    assert "depends_on: !reset {}" in FAKE.read_text(encoding="utf-8")
    assert app["environment"]["CLINIC_FAKE"] == "1"
    assert app["depends_on"] == {}
    assert fake["services"]["ollama"]["profiles"] == ["real"]
    assert fake["services"]["model-pull"]["profiles"] == ["real"]


def test_compose_cli_validates_all_variants() -> None:
    for files in ([BASE], [BASE, GPU], [BASE, FAKE]):
        result = _compose_config(*files)
        assert result.returncode == 0, result.stderr


def test_fake_compose_excludes_ollama_from_the_service_list() -> None:
    docker = _compose_cli()
    if docker is None:
        pytest.skip("docker compose CLI is not available")
    result = subprocess.run(  # noqa: S603 - fixed executable, no shell
        [docker, "compose", "-f", str(BASE), "-f", str(FAKE), "config", "--services"],
        capture_output=True,
        text=True,
        check=False,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
    services = {line.strip() for line in result.stdout.splitlines() if line.strip()}
    assert "ollama" not in services
    assert "model-pull" not in services
    assert "app" in services


def test_make_compose_bundle_contains_wheel_and_compose_files(tmp_path: Path) -> None:
    version = "9.9.9"
    wheel = tmp_path / f"rag_clinica_evaluado-{version}-py3-none-any.whl"
    wheel.write_bytes(b"fake wheel")
    out = tmp_path / "out"
    out.mkdir()
    result = subprocess.run(  # noqa: S603 - fixed executable, no shell
        [
            sys.executable,
            str(ROOT / "scripts" / "make_compose_bundle.py"),
            "--version",
            version,
            "--dist",
            str(tmp_path),
            "--out",
            str(out),
        ],
        capture_output=True,
        text=True,
        check=False,
        cwd=ROOT,
    )
    assert result.returncode == 0, result.stderr
    archive = out / f"rag-clinica-evaluado-compose-{version}.zip"
    assert archive.is_file()
    with zipfile.ZipFile(archive) as bundle:
        names = set(bundle.namelist())
    prefix = f"rag-clinica-evaluado-compose-{version}"
    for name in (
        "docker-compose.yml",
        "docker-compose.gpu.yml",
        "docker-compose.fake.yml",
        "Dockerfile",
        "entrypoint.sh",
        ".env.example",
        "README.md",
    ):
        assert f"{prefix}/{name}" in names, name
    assert f"{prefix}/{wheel.name}" in names
