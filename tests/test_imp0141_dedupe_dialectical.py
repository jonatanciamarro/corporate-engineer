from __future__ import annotations

from pathlib import Path

from corporate_engineer.models import TaskInput
from corporate_engineer.orchestrator.adversarial import AdversarialLoopCoordinator
from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph


def test_req_imp0141_pipeline_runs_dialectical_loop_once(tmp_path: Path, monkeypatch):
    """REQ-IMP-0141: MEDIUM/HIGH run executa run_dialectical_loop uma ├║nica vez."""
    calls: list[str] = []
    original = AdversarialLoopCoordinator.run_dialectical_loop

    def counting(self, **kwargs):
        calls.append(kwargs.get("plan_id", "?"))
        return original(self, **kwargs)

    monkeypatch.setattr(AdversarialLoopCoordinator, "run_dialectical_loop", counting)
    graph = AutonomousEngineeringGraph(
        task=TaskInput(
            ticket_id="IMP-0141",
            description="Implementar circuit breaker no servidor MCP com retry e telemetria",
            workspace_path=str(tmp_path),
            max_iterations=20,
        )
    )
    report = graph.run_pipeline(dry_run=True, strict_audit=False, auto_approve_gates=True)
    assert len(calls) == 1, f"run_dialectical_loop called {len(calls)} times: {calls}"
    plan = report.details.get("anticipation_plan") or {}
    dialectical = report.details.get("dialectical_result") or {}
    verdict_status = (dialectical.get("verdict") or {}).get("status")
    plan_verdict_status = (plan.get("adversarial_verdict") or {}).get("status")
    assert verdict_status == plan_verdict_status
