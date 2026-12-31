from __future__ import annotations

from pathlib import Path

from corporate_engineer.models import RunExecutionStatus, TaskInput
from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph
from corporate_engineer.quality.contract_enforcer import ContractAuditReport
from corporate_engineer.quality.phase_contract import PhaseContractViolation
from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine
from corporate_engineer.system_one.router import SystemOneRouter


def _router(tmp_path: Path) -> SystemOneRouter:
    return SystemOneRouter(engine=HeuristicDecisionEngine(), workspace_root=tmp_path)


def _graph(tmp_path: Path) -> AutonomousEngineeringGraph:
    return AutonomousEngineeringGraph(
        task=TaskInput(
            ticket_id="IMP-0138", description="x", workspace_path=str(tmp_path), max_iterations=2
        ),
        router=_router(tmp_path),
    )


def _patch_fast_audit(graph, monkeypatch):
    monkeypatch.setattr(
        graph.quality_runner, "run_secret_scan", lambda: {"passed": True, "findings": []}
    )
    monkeypatch.setattr(
        graph.quality_runner,
        "run_wiring_audit",
        lambda strict_reachability=False: {
            "passed": True,
            "report": {},
            "unwired_modules": [],
            "missing_test_modules": [],
            "runtime_reachability": {"passed": True},
            "strict_reachability": strict_reachability,
        },
    )
    monkeypatch.setattr(
        graph.quality_runner, "run_structure_audit", lambda: {"passed": True, "violations": []}
    )

    class _E:
        def __init__(self, workspace_root=None) -> None:
            pass

        def audit(self, scope="all", commit_message=None):
            return ContractAuditReport(
                workspace_root=".",
                passed=True,
                violations=[],
                checked_contracts=[scope],
                duration_ms=0,
            )

    monkeypatch.setattr("corporate_engineer.quality.contract_enforcer.ContractEnforcer", _E)
    monkeypatch.setattr(
        graph.quality_runner,
        "run_tests",
        lambda **kw: {
            "passed": True,
            "exit_code": 0,
            "stdout": "ok",
            "stderr": "",
            "command": "pytest",
            **kw,
        },
    )


def test_req_imp0138_run_pipeline_records_phase_contract(tmp_path, monkeypatch):
    """REQ-IMP-0138: run real captura eventos e publica phase_contract no details."""
    graph = _graph(tmp_path)
    _patch_fast_audit(graph, monkeypatch)
    report = graph.run_pipeline(dry_run=True, strict_audit=False, auto_approve_gates=True)
    assert report.details.get("phase_contract") is not None
    assert report.details["phase_contract"].get("events_count", 0) > 0


def test_req_imp0138_phase_contract_violation_blocks_gate2(tmp_path, monkeypatch):
    """REQ-IMP-0138: violacao de fase bloqueia antes do Gate 2."""
    graph = _graph(tmp_path)
    _patch_fast_audit(graph, monkeypatch)
    from corporate_engineer.quality.phase_contract import (
        PhaseContractAuditor,
        PhaseContractReport,
        PhaseContractStatus,
    )

    def fake_audit(self, events):
        return PhaseContractReport(
            passed=False,
            status=PhaseContractStatus.VIOLATION,
            violations=[
                PhaseContractViolation(
                    rule_id="X", phase="GATE_2", expected="a", observed="b", detail="boom"
                )
            ],
            events_count=len(events),
            rules_checked=1,
        )

    monkeypatch.setattr(PhaseContractAuditor, "audit", fake_audit)
    report = graph.run_pipeline(dry_run=True, strict_audit=False, auto_approve_gates=True)
    assert report.status == RunExecutionStatus.AUDIT_FAILED
    assert report.final_phase == "GATE_2"
    assert "Phase contract violation" in " ".join(report.warnings)
