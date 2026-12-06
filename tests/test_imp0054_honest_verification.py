"""
Shift-Left TDD for IMP-0054 / ADR-046 (Honest Verification):

Front 1 - Red Team mandatory per-axis verdicts, evidence-based NON_APPLICABLE,
          confidence derived from coverage (0.98 hardcoded is banned), optional judge engine.
Front 3 - Tiered suite: slow marker for measured E2E files, run_tests(marker), audit
          --test-marker, pre-push smoke gate with explicit timeout.
(Front 4 lives in tests/test_holdout.py and tests/test_evaluation.py.)
"""

from __future__ import annotations

import argparse
import json
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from corporate_engineer.models import NoulDecision, RedTeamAttackReport, RedTeamThreatCategory
from corporate_engineer.orchestrator.adversarial import (
    AdversarialLoopCoordinator,
    AdversarialRedTeam,
    collect_git_evidence,
)
from corporate_engineer.quality.gate import QualityGateRunner

REPO_ROOT = Path(__file__).resolve().parents[1]

AXES = {
    RedTeamThreatCategory.CONCURRENCY.value,
    RedTeamThreatCategory.FAULT_TOLERANCE.value,
    RedTeamThreatCategory.PRIVILEGE_MCP.value,
    RedTeamThreatCategory.NETWORK_TIMEOUTS.value,
    RedTeamThreatCategory.DATA_INTEGRITY.value,
}

_PLAIN_PLAN = "Implementar módulo de formatação de relatórios em markdown."
_RACE_PLAN = "Iniciar pool de workers sem controle de lock."
_FULL_PLAN = (
    "Pool de workers com race condition sem lock; "
    "ponto único de falha sem rollback; "
    "ferramenta MCP sem circuit breaker; "
    "subprocess sem timeout; "
    "dicionários mutáveis sem validação de esquema."
)


class _JudgeStub:
    """Stub SystemOne-like judge: denies the hypothesis with high confidence."""

    engine_name = "stub-judge"

    def decide_noul(self, state: str, hypothesis: str, instructions: str | None = None):
        return NoulDecision(
            decision=False,
            probability=0.9,
            rationale="stub judge: control present",
            engine_name=self.engine_name,
        )


# ------------------------------------------------------------------ Front 1


def test_attack_reports_verdict_for_all_five_axes() -> None:
    """Every axis always receives a finite verdict; a neutral plan stays UNKNOWN."""
    report: RedTeamAttackReport = AdversarialRedTeam().attack(plan_id="T", plan_text=_PLAIN_PLAN)

    assert set(report.axes_report) == AXES
    assert set(report.axes_report.values()) <= {
        "VULNERABLE",
        "MITIGATED",
        "NON_APPLICABLE",
        "UNKNOWN",
    }
    assert set(report.axes_report.values()) == {"UNKNOWN"}
    assert report.axes_unknown == sorted(AXES)


def test_attack_marks_keyword_axis_vulnerable() -> None:
    """A regex-detected flaw marks its axis VULNERABLE and raises the vulnerability."""
    report = AdversarialRedTeam().attack(plan_id="T", plan_text=_RACE_PLAN)

    assert report.axes_report["CONCURRENCY"] == "VULNERABLE"
    assert report.total_vulnerabilities >= 1
    assert report.axes_unknown  # remaining axes stay honest


def test_confidence_derived_from_axes_coverage() -> None:
    """Confidence is coverage-derived (0.2 per definitive axis) — never the old fixed 0.98."""
    result = AdversarialLoopCoordinator().run_dialectical_loop(
        plan_id="T", plan_text=_RACE_PLAN, risk_level="HIGH", force_attack=True
    )

    assert result.verdict.confidence_score == pytest.approx(0.2)
    assert result.verdict.confidence_score != 0.98


def test_full_axis_coverage_yields_full_confidence() -> None:
    """A plan attacked on all five axes reaches confidence 1.0."""
    result = AdversarialLoopCoordinator().run_dialectical_loop(
        plan_id="T", plan_text=_FULL_PLAN, risk_level="HIGH", force_attack=True
    )

    assert result.verdict.confidence_score == pytest.approx(1.0)
    assert set(result.initial_attack.axes_report.values()) == {"VULNERABLE"}


def test_self_certification_warning_for_thin_coverage() -> None:
    """A VERIFIED verdict over thin coverage must carry an explicit machine-readable warning."""
    result = AdversarialLoopCoordinator().run_dialectical_loop(
        plan_id="T", plan_text=_RACE_PLAN, risk_level="HIGH", force_attack=True
    )

    assert result.verdict.status.value == "VERIFIED"
    assert result.verdict.confidence_score < 0.4
    re_verification = result.re_verification
    assert re_verification is not None
    assert "SELF-CERTIFICATION RISK" in re_verification.attack_narrative


def test_evidence_justifies_non_applicable_axes() -> None:
    """Explicit evidence converts axes to NON_APPLICABLE (definitive for coverage)."""
    evidence = {
        "CONCURRENCY": "Nenhuma thread ou worker tocado pelo diff.",
        "NETWORK_TIMEOUTS": "Nenhum subprocesso ou chamada de rede alterada.",
    }
    report = AdversarialRedTeam().attack(plan_id="T", plan_text=_PLAIN_PLAN, evidence=evidence)

    assert report.axes_report["CONCURRENCY"] == "NON_APPLICABLE"
    assert report.axes_report["NETWORK_TIMEOUTS"] == "NON_APPLICABLE"
    assert report.axes_report["PRIVILEGE_MCP"] == "UNKNOWN"
    assert report.evidence_sources  # provenance recorded


def test_judge_engine_suppresses_regex_false_positive() -> None:
    """An injected independent judge can downgrade a regex hit to MITIGATED."""
    red_team = AdversarialRedTeam(judge_engine=_JudgeStub())
    report = red_team.attack(plan_id="T", plan_text=_RACE_PLAN)

    assert report.axes_report["CONCURRENCY"] == "MITIGATED"
    assert report.total_vulnerabilities == 0
    assert "stub-judge" in report.attack_narrative


def test_collect_git_evidence_from_workspace(tmp_path: Path) -> None:
    """Touched-scope axes stay absent from evidence (attack keeps them UNKNOWN)."""
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    target = tmp_path / "src" / "corporate_engineer" / "mcp" / "client.py"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("# touched\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(tmp_path), "add", "-A"], check=True)

    evidence = collect_git_evidence(tmp_path)

    assert "PRIVILEGE_MCP" not in evidence  # MCP touched → axis remains attackable
    assert evidence["provenance"].startswith("git status")

    empty_dir = tmp_path / "clean"
    empty_dir.mkdir()
    subprocess.run(["git", "init", "-q", str(empty_dir)], check=True)
    clean_evidence = collect_git_evidence(empty_dir)
    assert clean_evidence["PRIVILEGE_MCP"].startswith("Nenhum arquivo")


def test_cli_dialectic_evidence_from_git(capsys: Any) -> None:
    """CLI exposes --evidence-from-git and emits the axes report in JSON."""
    from corporate_engineer.cli.main import main as cli_main

    assert cli_main(["dialectic", _PLAIN_PLAN, "--evidence-from-git", "--format", "json"]) == 0
    out = capsys.readouterr().out
    payload = json.loads(out[out.index("{") :])
    assert set(payload["initial_attack"]["axes_report"]) == AXES


# ------------------------------------------------------------------ Front 3


def _fake_item(rel_path: str) -> SimpleNamespace:
    item = SimpleNamespace()
    item.fspath = REPO_ROOT / "tests" / rel_path
    item.markers = []
    item.add_marker = lambda marker: item.markers.append(marker)
    return item


def test_apply_tier_markers_marks_measured_e2e_files() -> None:
    """Only the measured E2E/pipeline files receive the slow marker."""
    from tests.suite_tiers import SLOW_TEST_FILES, apply_tier_markers

    slow_item = _fake_item("test_autonomous_runner.py")
    unit_item = _fake_item("test_runtime_reachability_audit.py")
    apply_tier_markers([slow_item, unit_item])

    assert len(slow_item.markers) == 1
    assert len(unit_item.markers) == 0
    assert "test_autonomous_runner.py" in SLOW_TEST_FILES
    assert "test_auto_wiring_integrity.py" in SLOW_TEST_FILES


def test_slow_list_never_hides_unit_tests() -> None:
    """The slow list is additive to unit suites — reachability/runtime honesty stay fast."""
    from tests.suite_tiers import SLOW_TEST_FILES

    assert "test_runtime_reachability_audit.py" not in SLOW_TEST_FILES
    assert "test_mcp_runtime_tools.py" not in SLOW_TEST_FILES
    assert "test_system_one_wave3_skill_routing_active_learning.py" not in SLOW_TEST_FILES


def test_run_tests_supports_marker_filter(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """run_tests(marker=...) injects ``-m <marker>``; without it no marker is added.

    Uses a project root without ``.venv`` so the command shape matches CI
    (``python -m pytest``), where the module flag must not be confused with the
    marker flag — the regression that broke PR #53's first CI run.
    """
    captured: dict[str, Any] = {}

    def _fake_run(cmd_list, **kwargs):
        captured["cmd"] = list(cmd_list)
        return subprocess.CompletedProcess(cmd_list, 0, stdout="ok", stderr="")

    monkeypatch.setattr("corporate_engineer.quality.gate.subprocess.run", _fake_run)
    runner = QualityGateRunner(project_root=tmp_path)
    runner.run_tests(timeout=30.0, marker="not slow")
    cmd = captured["cmd"]
    assert cmd[-2:] == ["-m", "not slow"]

    runner.run_tests(timeout=30.0)
    assert "not slow" not in captured["cmd"]


def test_audit_strict_budget_covers_full_suite(
    monkeypatch: pytest.MonkeyPatch, capsys: Any
) -> None:
    """``audit --strict`` must budget the full suite (>= 900s), not the old 300s.

    The suite is ~326s on Windows; a 300s default guaranteed a false FAIL under
    normal load progression (IMP-0054 regression observed after the merge).
    """
    from corporate_engineer.cli.commands.quality import handle_audit

    captured: dict[str, Any] = {}

    def _fake_run_tests(self, timeout=0.0, marker=None):
        captured["timeout"] = timeout
        captured["marker"] = marker
        return {"passed": True, "command": "pytest", "exit_code": 0, "stdout": "", "stderr": ""}

    def _fake_secret_scan(self):
        return {"passed": True, "findings": []}

    def _fake_wiring_audit(self, strict_reachability=False):
        return {
            "passed": True,
            "unwired_modules": [],
            "missing_test_modules": [],
            "report": {},
            "runtime_reachability": {},
        }

    monkeypatch.setattr(QualityGateRunner, "run_tests", _fake_run_tests)
    monkeypatch.setattr(QualityGateRunner, "run_secret_scan", _fake_secret_scan)
    monkeypatch.setattr(QualityGateRunner, "run_wiring_audit", _fake_wiring_audit)
    monkeypatch.delenv("CORP_TEST_TIMEOUT", raising=False)

    args = argparse.Namespace(
        path=".", strict=True, wiring=False, mutation=False, format="json", test_marker=None
    )
    assert handle_audit(args) == 0
    capsys.readouterr()
    assert captured["timeout"] >= 900.0
    assert captured["marker"] is None


def test_audit_cli_accepts_test_marker() -> None:
    """audit --strict --test-marker passes the marker down to run_tests."""
    from corporate_engineer.cli.commands.quality import register_audit_parser

    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command")
    register_audit_parser(subparsers)
    args = parser.parse_args(["audit", "--strict", "--test-marker", "not slow"])
    assert args.test_marker == "not slow"
    default_args = parser.parse_args(["audit", "--strict"])
    assert default_args.test_marker is None


def test_hook_subprocess_budget_tolerates_cold_start() -> None:
    """Hook subprocess tests must budget >= 30s.

    The advisor cold-starts in ~5-7s and exceeded the old 15s limit when pytest
    and ``audit`` ran in parallel (observed flake after PR #53). The hook itself
    is fast; the test must not race the machine.
    """
    from tests.test_hook_resilience_and_rule_triggers import HOOK_TEST_TIMEOUT_SECONDS

    assert HOOK_TEST_TIMEOUT_SECONDS >= 30.0


def test_pre_push_hook_runs_smoke_with_explicit_timeout(tmp_path: Path) -> None:
    """The versioned pre-push hook gates on the smoke tier with an explicit timeout."""
    from corporate_engineer.quality.git_hooks_installer import install_git_hooks

    (tmp_path / ".git" / "hooks").mkdir(parents=True, exist_ok=True)
    assert install_git_hooks(tmp_path) is True

    hook = (tmp_path / ".git" / "hooks" / "pre-push").read_text(encoding="utf-8")
    assert "--test-marker" in hook and "not slow" in hook
    assert "CORP_TEST_TIMEOUT" in hook
    assert "audit --strict" in hook  # still strict — but scoped to the smoke tier
    pre_commit = (tmp_path / ".git" / "hooks" / "pre-commit").read_text(encoding="utf-8")
    # Windows cp1252 consoles must never turn a clean scan into a fake security failure.
    assert "PYTHONIOENCODING=utf-8" in hook
    assert "PYTHONIOENCODING=utf-8" in pre_commit
