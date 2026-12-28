"""tests/test_sprint3_ci_coverage.py - Shift-Left TDD Suite for Sprint 3.

Covers:
- IMP-0091: the smoke job excludes the slow tier (no duplicated execution).
- IMP-0092 / IMP-0104: both tiers publish coverage data and a combined gate
  enforces the floor declared in pyproject.toml.
- IMP-0099: the nightly mutation workflow is scheduled, manual-dispatchable
  and bounded by --max-mutants.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
CI_YML = WORKSPACE_ROOT / ".github" / "workflows" / "ci.yml"
MUTATION_YML = WORKSPACE_ROOT / ".github" / "workflows" / "mutation-nightly.yml"
PYPROJECT = WORKSPACE_ROOT / "pyproject.toml"


def test_ci_smoke_job_excludes_slow_tier() -> None:
    """IMP-0091: the fast job runs the smoke tier and the slow job the slow tier."""
    text = CI_YML.read_text(encoding="utf-8")
    assert '-m "not slow"' in text
    assert "-m slow" in text


def test_ci_collects_and_combines_coverage_with_floor() -> None:
    """IMP-0092/IMP-0104: per-job coverage data is combined and the floor enforced."""
    text = CI_YML.read_text(encoding="utf-8")
    assert "COVERAGE_FILE: .coverage.fast" in text
    assert "COVERAGE_FILE: .coverage.slow" in text
    assert "coverage combine" in text
    assert "coverage report" in text
    assert "needs: [pre-flight-gate, slow-tier]" in text
    # The floor is enforced ONLY by the combined gate -- partial tiers must not fail on it.
    assert text.count("--cov-fail-under=0") == 2

    config = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    floor = config["tool"]["coverage"]["report"]["fail_under"]
    assert floor >= 80


def test_mutation_nightly_workflow_is_scheduled_and_capped() -> None:
    """IMP-0099: nightly mutation run exists, bounded by --max-mutants."""
    text = MUTATION_YML.read_text(encoding="utf-8")
    assert "schedule:" in text
    assert "workflow_dispatch:" in text
    assert "--mutation" in text
    assert "--max-mutants" in text


def test_ci_diff_coverage_gate_enforces_changed_src_lines() -> None:
    """IMP-0131: diff-coverage gate blocks uncovered changed src lines."""
    text = CI_YML.read_text(encoding="utf-8")
    assert "diff-cover coverage.xml" in text
    assert "--compare-branch=origin/main" in text
    assert "--fail-under=80" in text
    assert "--include \"src/*\"" in text
    assert "coverage xml" in text

    config = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    dev = config.get("project", {}).get("optional-dependencies", {}).get("dev", [])
    assert any("diff-cover" in dep for dep in dev)
