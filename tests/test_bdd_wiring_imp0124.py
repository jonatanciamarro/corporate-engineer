"""Shift-Left TDD (IMP-0124): wiring BDD/ATDD no Corp-Pipeline vivo.

RED esperado antes da Fase 3: skill/workflow ainda nao citam BDD e o
plugin `pytest_bdd` ainda nao e dependencia do projeto.
"""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_corp_pipeline_skill_mandates_bdd_for_medium_high() -> None:
    skill = (ROOT / ".agents" / "skills" / "corp-pipeline" / "SKILL.md").read_text(encoding="utf-8")
    lowered = skill.lower()
    assert "bdd" in lowered
    assert ".feature" in lowered
    assert "given/when/then" in lowered or "given, when, then" in lowered


def test_pipeline_workflow_mentions_bdd_red() -> None:
    workflow = (ROOT / ".agents" / "workflows" / "pipeline.md").read_text(encoding="utf-8")
    lowered = workflow.lower()
    assert "bdd" in lowered
    assert ".feature" in lowered


def test_pytest_bdd_plugin_is_available() -> None:
    import pytest_bdd  # noqa: F401


def test_pilot_feature_and_steps_exist() -> None:
    assert (ROOT / "tests" / "features" / "state_size_contract.feature").is_file()
    assert (ROOT / "tests" / "step_defs" / "test_state_size_steps.py").is_file()


def test_malformed_feature_without_step_binding_fails_closed(tmp_path: Path) -> None:
    """CHAOS-002: cenario sem binding de step falha fechado, nunca passa calado."""
    (tmp_path / "broken.feature").write_text(
        "Feature: Quebrado\n"
        "  Scenario: Sem binding\n"
        "    Given um passo que ninguem definiu\n"
        "    When qualquer coisa\n"
        "    Then nada acontece\n",
        encoding="utf-8",
    )
    (tmp_path / "test_broken_bdd.py").write_text(
        "from pytest_bdd import scenarios\nscenarios('broken.feature')\n",
        encoding="utf-8",
    )
    proc = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", str(tmp_path / "test_broken_bdd.py")],
        cwd=str(tmp_path),
        check=False,
        capture_output=True,
        text=True,
        timeout=120,
    )
    output = (proc.stdout + proc.stderr).lower()
    assert proc.returncode != 0
    assert "step" in output
