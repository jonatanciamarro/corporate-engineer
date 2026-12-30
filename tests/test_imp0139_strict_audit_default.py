from __future__ import annotations

from pathlib import Path

from corporate_engineer.cli.parser import build_parser
from corporate_engineer.models import TaskInput
from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph
from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine
from corporate_engineer.system_one.router import SystemOneRouter


def _router(tmp_path: Path) -> SystemOneRouter:
    return SystemOneRouter(engine=HeuristicDecisionEngine(), workspace_root=tmp_path)


def _resolve(args):
    dry_run = getattr(args, "dry_run", False)
    strict_audit_arg = getattr(args, "strict_audit", None)
    return (not dry_run) if strict_audit_arg is None else bool(strict_audit_arg)


def test_req_imp0139_cli_default_strict_on_live():
    """REQ-IMP-0139: cli run default strict_audit True em live."""
    parser = build_parser()
    args = parser.parse_args(["run", "--ticket", "T", "--task", "x"])
    assert _resolve(args) is True


def test_req_imp0139_cli_no_strict_audit_opt_out():
    """REQ-IMP-0139: --no-strict-audit desliga strict."""
    parser = build_parser()
    args = parser.parse_args(["run", "--ticket", "T", "--task", "x", "--no-strict-audit"])
    assert _resolve(args) is False


def test_req_imp0139_cli_dry_run_default_fast():
    """REQ-IMP-0139: dry-run defaulta fast (strict off) para simula??o r?pida."""
    parser = build_parser()
    args = parser.parse_args(["run", "--ticket", "T", "--task", "x", "--dry-run"])
    assert _resolve(args) is False


def test_req_imp0139_cli_dry_run_can_force_strict():
    """REQ-IMP-0139: dry-run pode for?ar strict explicitamente."""
    parser = build_parser()
    args = parser.parse_args(["run", "--ticket", "T", "--task", "x", "--dry-run", "--strict-audit"])
    assert _resolve(args) is True


def test_req_imp0139_graph_audit_uses_full_suite_timeout(tmp_path, monkeypatch):
    """REQ-IMP-0139: _run_audit_checks usa timeout de suite completa por default."""
    graph = AutonomousEngineeringGraph(
        task=TaskInput(ticket_id="T", description="x", workspace_path=str(tmp_path), max_iterations=2),
        router=_router(tmp_path),
    )
    captured = {}
    monkeypatch.setattr(graph.quality_runner, "run_secret_scan", lambda: {"passed": True, "findings": []})
    monkeypatch.setattr(graph.quality_runner, "run_wiring_audit", lambda strict_reachability=False: {"passed": True, "report": {}, "unwired_modules": [], "missing_test_modules": [], "runtime_reachability": {"passed": True}, "strict_reachability": strict_reachability})
    monkeypatch.setattr(graph.quality_runner, "run_structure_audit", lambda: {"passed": True, "violations": []})
    class _E:
        def __init__(self, workspace_root=None):
            pass
        def audit(self, scope="all", commit_message=None):
            from corporate_engineer.quality.contract_enforcer import ContractAuditReport
            return ContractAuditReport(workspace_root=".", passed=True, violations=[], checked_contracts=[scope], duration_ms=0)
    monkeypatch.setattr("corporate_engineer.quality.contract_enforcer.ContractEnforcer", _E)
    def fake_run_tests(**kwargs):
        captured.update(kwargs)
        return {"passed": True, "exit_code": 0, "stdout": "ok", "stderr": "", "command": "pytest"}
    monkeypatch.setattr(graph.quality_runner, "run_tests", fake_run_tests)
    graph._phase_executor._run_audit_checks(
        probes_ok=True, strict_audit=True, details={}, warnings=[]
    )
    assert captured.get("timeout") == 900.0
