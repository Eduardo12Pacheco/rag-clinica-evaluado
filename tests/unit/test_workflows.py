"""Contract tests for the GitHub Actions workflows (S61, S65, T22).

The workflows are the release pipeline: every action must be pinned, the CI
graph must cover lint, the three-OS test matrix, the eval/experiment gates, the
UI, the Playwright suite, Docker and the binary smoke matrix, and the release
workflow must build, verify and publish every artifact with the least
privilege required.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
WORKFLOWS = ROOT / ".github" / "workflows"
PINNED_ACTION = re.compile(r"^[^@\s]+@v\d+\.\d+\.\d+$")


def _load(name: str) -> dict[str, Any]:
    data = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
    assert isinstance(data, dict)
    # PyYAML resolves the bare key ``on`` as a boolean under YAML 1.1.
    if "on" not in data and True in data:
        data["on"] = data.pop(True)
    return data


def _jobs(workflow: dict[str, Any]) -> dict[str, Any]:
    jobs = workflow.get("jobs")
    assert isinstance(jobs, dict)
    return jobs


def _run_text(job: dict[str, Any]) -> str:
    runs: list[str] = []
    for step in job.get("steps", []):
        value = step.get("run")
        if isinstance(value, str):
            runs.append(value)
    return "\n".join(runs)


def _all_uses(workflow: dict[str, Any]) -> list[str]:
    uses: list[str] = []
    for job in _jobs(workflow).values():
        for step in job.get("steps", []):
            value = step.get("uses")
            if isinstance(value, str):
                uses.append(value)
    return uses


def _job_text(job: dict[str, Any]) -> str:
    """Return every run command plus the environment it receives."""
    parts = [_run_text(job)]
    for step in job.get("steps", []):
        environment = step.get("env")
        if isinstance(environment, dict):
            parts.extend(f"{key}={value}" for key, value in environment.items())
    return "\n".join(parts)


@pytest.fixture(scope="module")
def ci() -> dict[str, Any]:
    return _load("ci.yml")


@pytest.fixture(scope="module")
def release() -> dict[str, Any]:
    return _load("release.yml")


@pytest.mark.parametrize("workflow_name", ["ci.yml", "release.yml"])
def test_every_action_is_pinned_to_a_full_tag(workflow_name: str) -> None:
    workflow = _load(workflow_name)
    uses = _all_uses(workflow)
    assert uses, "workflow has no actions"
    unpinned = [value for value in uses if not PINNED_ACTION.match(value)]
    assert unpinned == [], f"unpinned actions: {unpinned}"


def test_ci_has_read_only_default_permissions_and_concurrency(ci: dict[str, Any]) -> None:
    assert ci["permissions"] == {"contents": "read"}
    assert ci["concurrency"]["group"]
    assert ci["concurrency"]["cancel-in-progress"] is True


def test_ci_job_graph(ci: dict[str, Any]) -> None:
    assert set(_jobs(ci)) == {
        "lint",
        "test",
        "eval-gate",
        "ui",
        "e2e",
        "docker",
        "security",
        "binary-smoke",
    }


def test_test_matrix_covers_three_operating_systems(ci: dict[str, Any]) -> None:
    matrix = _jobs(ci)["test"]["strategy"]["matrix"]
    combos = {(item["os"], item["python"]) for item in matrix["include"]}
    assert {
        ("ubuntu-24.04", "3.12"),
        ("ubuntu-24.04", "3.13"),
        ("windows-2025", "3.12"),
        ("macos-15", "3.12"),
    } == combos


def test_lint_job_runs_every_docs_drift_check(ci: dict[str, Any]) -> None:
    text = _run_text(_jobs(ci)["lint"])
    expected = [
        "clinic-rag graph --mermaid --check",
        "clinic-rag config docs --check",
        "clinic-rag api openapi --check",
        "clinic-rag eval docs --check",
        "experiment report evals/results/experiments.fake.json --check",
        "scripts/gen_format_fixtures.py --check",
        "scripts/render_readme_metrics.py --check",
        "scripts/check_third_party.py",
        "scripts/gen_hero.py --check",
    ]
    missing = [command for command in expected if command not in text]
    assert missing == [], f"missing lint drift commands: {missing}"


def test_eval_gate_runs_both_committed_gates(ci: dict[str, Any]) -> None:
    text = _run_text(_jobs(ci)["eval-gate"])
    assert "eval --full --gate evals/baseline.fake.json" in text
    assert (
        "experiment run --preset default --fake --compare evals/results/experiments.fake.json"
    ) in text


def test_ui_job_builds_and_audits_the_spa(ci: dict[str, Any]) -> None:
    text = _run_text(_jobs(ci)["ui"])
    for command in (
        "pnpm --dir ui install --frozen-lockfile",
        "pnpm --dir ui lint",
        "pnpm --dir ui typecheck",
        "pnpm --dir ui test",
        "pnpm --dir ui build",
        "pnpm --dir ui audit --prod",
    ):
        assert command in text, command


def test_e2e_job_installs_browsers_and_uploads_failures(ci: dict[str, Any]) -> None:
    job = _jobs(ci)["e2e"]
    text = _run_text(job)
    assert "playwright install --with-deps chromium" in text
    assert "pnpm --dir ui e2e" in text
    uploads = [
        step
        for step in job["steps"]
        if isinstance(step.get("uses"), str) and "upload-artifact" in step["uses"]
    ]
    assert uploads, "e2e must upload the Playwright report on failure"
    assert any("failure()" in str(step.get("if", "")) for step in uploads)


def test_docker_job_builds_and_smokes_the_fake_compose_stack(ci: dict[str, Any]) -> None:
    text = _run_text(_jobs(ci)["docker"])
    assert "docker compose" in text
    assert "docker-compose.fake.yml" in text
    assert "up -d --build" in text
    assert "/api/v1/ready" in text
    assert "down -v" in text


def test_security_job_covers_secrets_python_and_node(ci: dict[str, Any]) -> None:
    job = _jobs(ci)["security"]
    uses = _all_uses({"jobs": {"security": job}})
    assert any("gitleaks" in value for value in uses)
    text = _run_text(job)
    assert "pip-audit" in text
    assert "pnpm --dir ui audit --prod" in text


def test_binary_smoke_matrix_runs_bundle_and_smoke(ci: dict[str, Any]) -> None:
    job = _jobs(ci)["binary-smoke"]
    triggers = ci["on"]
    assert "push" in triggers
    assert "workflow_dispatch" in triggers
    matrix = job["strategy"]["matrix"]["include"]
    assert {item["os"] for item in matrix} == {"ubuntu-24.04", "windows-2025", "macos-15"}
    text = _run_text(job)
    assert "scripts/build_bundle.py" in text
    assert "scripts/smoke_install.py" in text
    assert any("upload-artifact" in value for value in _all_uses({"jobs": {"binary": job}}))


def test_release_workflow_triggers_on_version_tags(release: dict[str, Any]) -> None:
    triggers = release["on"]
    assert triggers["push"]["tags"] == ["v*"]
    assert release["permissions"] == {"contents": "read"}


def test_release_job_graph(release: dict[str, Any]) -> None:
    jobs = _jobs(release)
    assert set(jobs) == {
        "verify",
        "wheel",
        "binaries",
        "compose",
        "installer-smoke",
        "release",
    }
    assert set(jobs["release"]["needs"]) == {
        "verify",
        "wheel",
        "binaries",
        "compose",
        "installer-smoke",
    }
    assert jobs["release"]["permissions"] == {"contents": "write"}
    assert jobs["installer-smoke"]["needs"] == "binaries"
    assert jobs["compose"]["needs"] == "wheel"


def test_release_verify_checks_tag_version_and_changelog(release: dict[str, Any]) -> None:
    text = _run_text(_jobs(release)["verify"])
    assert "GITHUB_REF_NAME" in text
    assert "pyproject.toml" in text or "clinic_rag" in text
    assert "CHANGELOG.md" in text


def test_release_builds_binaries_and_compose_bundle(release: dict[str, Any]) -> None:
    binaries = _jobs(release)["binaries"]
    text = _run_text(binaries)
    assert "scripts/build_bundle.py" in text
    compose_text = _run_text(_jobs(release)["compose"])
    assert "scripts/make_compose_bundle.py" in compose_text
    release_text = _run_text(_jobs(release)["release"])
    assert "SHA256SUMS" in release_text
    assert "gh release create" in release_text
    release_job = _jobs(release)["release"]
    assert any("git-cliff" in value for value in _all_uses({"jobs": {"release": release_job}}))
    assert "packaging/install.sh" in release_text
    assert "packaging/install.ps1" in release_text


def test_release_installer_smoke_exercises_both_installers(release: dict[str, Any]) -> None:
    text = _job_text(_jobs(release)["installer-smoke"])
    assert "packaging/install.sh" in text
    assert "packaging/install.ps1" in text
    assert "--check" in text
    assert "-Check" in text
    assert "CLINIC_INSTALL_BASE_URL" in text
