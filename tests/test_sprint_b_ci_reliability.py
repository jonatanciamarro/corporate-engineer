"""Shift-Left TDD: Sprint B -- CI e confiabilidade (IMP-0117/0118/0119)."""

from __future__ import annotations

from pathlib import Path

import yaml

WORKSPACE = Path(__file__).resolve().parents[1]


def _load(rel: str) -> dict:
    raw = (WORKSPACE / rel).read_text(encoding="utf-8")
    return yaml.safe_load(raw)


def _ci() -> dict:
    return _load(".github/workflows/ci.yml")


# --- IMP-0117: CI Windows + orcamento de execucao ----------------------------


def test_every_ci_job_has_timeout_and_concurrency() -> None:
    ci = _ci()
    concurrency = ci.get("concurrency") or {}
    assert concurrency.get("cancel-in-progress") is True
    for name, job in ci["jobs"].items():
        assert "timeout-minutes" in job, f"job {name} sem timeout-minutes"


def test_windows_smoke_job_runs_the_smoke_tier() -> None:
    job = _ci()["jobs"].get("windows-smoke")
    assert job is not None, "job windows-smoke ausente"
    assert job["runs-on"] == "windows-latest"
    commands = "\n".join(str(step.get("run", "")) for step in job["steps"])
    assert "not slow" in commands
    assert "pytest" in commands
    # CI has no repository .venv: the launcher must use the setup-python interpreter
    # through the documented IMP-0100 override instead of falling back to `py`.
    assert (job.get("env") or {}).get("CORP_PYTHON_BIN") == "python"


# --- IMP-0118: vulnerabilidades de dependencias --------------------------------


def test_pip_audit_runs_after_upgrading_setuptools() -> None:
    """The runner's bundled setuptools is audited too -- upgrade it before pip-audit."""
    steps = _ci()["jobs"]["pre-flight-gate"]["steps"]
    install_idx = next(
        i for i, step in enumerate(steps) if "Install Dependencies" in str(step.get("name", ""))
    )
    audit_idx = next(i for i, step in enumerate(steps) if "pip-audit" in str(step.get("run", "")))
    assert install_idx < audit_idx
    assert "setuptools" in str(steps[install_idx].get("run", ""))


def test_pip_audit_and_dependabot_configured() -> None:
    ci_text = (WORKSPACE / ".github/workflows/ci.yml").read_text(encoding="utf-8")
    assert "pip-audit" in ci_text

    dependabot_path = WORKSPACE / ".github/dependabot.yml"
    assert dependabot_path.is_file()
    config = yaml.safe_load(dependabot_path.read_text(encoding="utf-8"))
    ecosystems = {update["package-ecosystem"] for update in config["updates"]}
    assert {"pip", "github-actions"} <= ecosystems


def test_dev_dependencies_include_audit_and_randomization() -> None:
    text = (WORKSPACE / "pyproject.toml").read_text(encoding="utf-8")
    optional_dev = (
        text.split("[project.optional-dependencies]", 1)[1].split("dev = [", 1)[1].split("]", 1)[0]
    )
    group_dev = text.split("[dependency-groups]", 1)[1].split("dev = [", 1)[1].split("]", 1)[0]
    for section in (optional_dev, group_dev):
        assert "pip-audit" in section
        assert "pytest-randomly" in section


# --- IMP-0119: deteccao noturna de flakes -------------------------------------


def test_flaky_nightly_workflow_runs_smoke_twice() -> None:
    path = WORKSPACE / ".github/workflows/flaky-nightly.yml"
    assert path.is_file()
    text = path.read_text(encoding="utf-8")
    assert "schedule" in text
    assert "workflow_dispatch" in text

    workflow = yaml.safe_load(text)
    run_commands = [
        str(step.get("run", "")) for job in workflow["jobs"].values() for step in job["steps"]
    ]
    assert sum("pytest" in command for command in run_commands) >= 2
    assert any("randomly" in command for command in run_commands)
