from __future__ import annotations

from pathlib import Path

from corporate_engineer.models import TaskInput
from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph
from corporate_engineer.quality.contract_enforcer import ContractAuditReport, ContractViolation
from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine
from corporate_engineer.system_one.router import SystemOneRouter


def _router(tmp_path: Path) -> SystemOneRouter:
    return SystemOneRouter(engine=HeuristicDecisionEngine(), workspace_root=tmp_path)


def _graph(tmp_path: Path) -> AutonomousEngineeringGraph:
    return AutonomousEngineeringGraph(
        task=TaskInput(ticket_id="IMP-0137", description="x", workspace_path=str(tmp_path), max_iterations=2),
        router=_router(tmp_path),
    )


def _ok_wiring(strict_reachability: bool = False):
    return {
        "passed": True,
        "report": {},
        "unwired_modules": [],
        "missing_test_modules": [],
        "runtime_reachability": {"passed": True},
        "strict_reachability": strict_reachability,
    }


def _passing_contracts(self=None, scope: str = "all", commit_message: str | None = None) -> ContractAuditReport:
    return ContractAuditReport(workspace_root='.', passed=True, violations=[], checked_contracts=[scope], duration_ms=0)


def _block_contracts(self=None, scope: str = "all", commit_message: str | None = None) -> ContractAuditReport:
    return ContractAuditReport(
        workspace_root='.',
        passed=False,
        checked_contracts=[scope],
        duration_ms=0,
        violations=[
            ContractViolation(
                contract_id="adr-integrity",
                severity="BLOCK",
                detail="duplicate ADR",
                remediation="fix",
            ),
        ],
    )


def _patch_common(graph, monkeypatch, *, wiring=None, structure=None, contracts=None):
    monkeypatch.setattr(graph.quality_runner, "run_secret_scan", lambda: {"passed": True, "findings": []})
    monkeypatch.setattr(graph.quality_runner, "run_wiring_audit", wiring or (lambda strict_reachability=False: _ok_wiring(strict_reachability)))
    monkeypatch.setattr(graph.quality_runner, "run_structure_audit", structure or (lambda: {"passed": True, "violations": []}))
    monkeypatch.setattr(graph.quality_runner, "run_tests", lambda **kw: {"passed": True, "exit_code": 0, "stdout": "ok", "stderr": "", "command": "pytest", **kw})
    monkeypatch.setattr("corporate_engineer.quality.contract_enforcer.ContractEnforcer.audit", contracts or _passing_contracts)


def test_req_imp0137_strict_blocks_on_contract_violation(tmp_path, monkeypatch):
    """REQ-IMP-0137: strict audit bloqueia violacao BLOCK de contrato."""
    graph = _graph(tmp_path)
    _patch_common(graph, monkeypatch, contracts=_block_contracts)
    passed, _, _ = graph._phase_executor._run_audit_checks(probes_ok=True, strict_audit=True, details={}, warnings=[])
    assert passed is False


def test_req_imp0137_strict_blocks_on_structure_failure(tmp_path, monkeypatch):
    """REQ-IMP-0137: strict audit bloqueia baseline estrutural falho."""
    graph = _graph(tmp_path)
    _patch_common(graph, monkeypatch, structure=lambda: {"passed": False, "violations": [{"rule": "baseline_growth"}]})
    passed, _, _ = graph._phase_executor._run_audit_checks(probes_ok=True, strict_audit=True, details={}, warnings=[])
    assert passed is False


def test_req_imp0137_strict_uses_reachability_strict_wiring(tmp_path, monkeypatch):
    """REQ-IMP-0137: strict audit usa wiring com strict_reachability=True."""
    graph = _graph(tmp_path)
    captured = {}
    def fake_wiring(strict_reachability=False):
        captured["strict_reachability"] = strict_reachability
        return _ok_wiring(strict_reachability)
    _patch_common(graph, monkeypatch, wiring=fake_wiring)
    graph._phase_executor._run_audit_checks(probes_ok=True, strict_audit=True, details={}, warnings=[])
    assert captured.get("strict_reachability") is True


def test_req_imp0137_fast_path_does_not_block_on_contracts(tmp_path, monkeypatch):
    """REQ-IMP-0137: fast-path (strict_audit False) n?o bloqueia por contratos/estrutura."""
    graph = _graph(tmp_path)
    def boom(*a, **k):
        raise AssertionError("should not be called in fast path")
    _patch_common(graph, monkeypatch, contracts=boom, structure=boom)
    passed, _, _ = graph._phase_executor._run_audit_checks(probes_ok=True, strict_audit=False, details={}, warnings=[])
    assert passed is True
