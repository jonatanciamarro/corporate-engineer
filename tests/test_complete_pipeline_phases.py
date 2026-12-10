"""
Shift-Left TDD suite for IMP-0046 / ADR-039:
Complete Corp-Pipeline Orchestrator Phases (including Red Team 1.5, Transcendence 1.6,
Re-Verification 1.7 / Chaos Matrix, Gate 1, Shift-Left TDD, Pre-Flight, Gate 2, and Phase 6)
across both `.agents/` protocols and `AutonomousEngineeringGraph` runtime FSM.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from corporate_engineer.cli import main
from corporate_engineer.cli.commands.orchestrator import DAG_PHASES, DAG_TRANSITIONS
from corporate_engineer.models import (
    AdversarialVerdict,
    AgentState,
    ChaosTestCase,
    DialecticalLoopResult,
    RedTeamAttackReport,
    RedTeamThreatCategory,
    RedTeamVerdictStatus,
    RedTeamVulnerability,
    RedTeamVulnerabilitySeverity,
    TaskInput,
    TranscendencePlan,
)
from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph
from corporate_engineer.prompt.refiner import ContextAwarePromptRefiner

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent


def test_agent_state_exposes_frozen_adversarial_and_phase_history_fields() -> None:
    """AgentState must carry frozen adversarial_verdict, chaos_matrix, invariants, and phase_history."""
    task = TaskInput(
        ticket_id="IMP-0046-STATE",
        description="Verify frozen adversarial state fields",
        workspace_path=".",
    )
    state = AgentState(task=task)
    assert state.phase == "PLANNING"
    assert state.adversarial_verdict is None
    assert state.chaos_matrix == []
    assert state.structural_invariants == []
    assert state.phase_history == []

    with pytest.raises(ValidationError):
        state.phase_history = ["PLANNING"]  # type: ignore[misc]


def test_graph_fsm_supports_full_redteam_transcendence_reverify_lifecycle(tmp_path: Path) -> None:
    """AutonomousEngineeringGraph must support PLANNING -> RED_TEAM -> TRANSCENDENCE -> REVERIFY -> TDD."""
    task = TaskInput(
        ticket_id="IMP-0046-FSM",
        description="Implementar worker pool com threads sem controle de lock e chamada sem timeout",
        workspace_path=str(tmp_path),
        max_iterations=12,
    )
    graph = AutonomousEngineeringGraph(task=task)

    s1 = graph.step_plan(
        "Plano com threads e endpoints externos sem timeout", include_adversarial=True
    )
    assert s1.phase == "RED_TEAM"
    assert "PLANNING" in s1.phase_history

    s2 = graph.step_red_team()
    assert s2.phase == "TRANSCENDENCE"
    assert "RED_TEAM" in s2.phase_history
    assert "red_team_attack" in s2.contracts

    s3 = graph.step_transcend()
    assert s3.phase == "REVERIFY"
    assert "TRANSCENDENCE" in s3.phase_history
    assert len(s3.structural_invariants) >= 1

    # IMP-0060: strict mode now blocks template-only self-certification.
    s4_strict = graph.step_reverify(strict_adversarial=True)
    assert s4_strict.phase == "REVERIFY"
    assert s4_strict.error is not None

    s4 = graph.step_reverify(strict_adversarial=False)
    assert s4.phase == "TDD"
    assert "REVERIFY" in s4.phase_history
    assert s4.adversarial_verdict is not None
    assert s4.adversarial_verdict.status == RedTeamVerdictStatus.HARDEN_REQUIRED
    assert len(s4.chaos_matrix) >= 1


def test_graph_step_reverify_blocks_tdd_when_harden_required_and_strict(tmp_path: Path) -> None:
    """Phase 1.7 strict_adversarial=True must block advance to TDD when verdict is HARDEN_REQUIRED."""
    task = TaskInput(
        ticket_id="IMP-0046-BLOCK",
        description="Test strict adversarial gate blocking",
        workspace_path=str(tmp_path),
        max_iterations=10,
    )
    graph = AutonomousEngineeringGraph(task=task)
    graph.step_plan("Unsafe plan", include_adversarial=True)
    vuln = RedTeamVulnerability(
        id="VULN-001",
        category=RedTeamThreatCategory.CONCURRENCY,
        severity=RedTeamVulnerabilitySeverity.CRITICAL,
        title="Race condition",
        description="Shared mutable state without lock",
        attack_vector="Concurrent write",
        target_component="worker",
    )
    attack = RedTeamAttackReport(
        plan_id="IMP-0046-BLOCK",
        total_vulnerabilities=1,
        vulnerabilities=[vuln],
        highest_severity=RedTeamVulnerabilitySeverity.CRITICAL,
        is_blocked=True,
    )
    graph.step_red_team(attack_report=attack)
    graph.step_transcend(
        transcendence_plan=TranscendencePlan(
            plan_id="IMP-0046-BLOCK",
            hardenings=[],
            structural_invariants=[],
            residual_risk="CRITICAL",
        )
    )

    blocked_loop = DialecticalLoopResult(
        plan_id="IMP-0046-BLOCK",
        initial_attack=attack,
        transcendence=TranscendencePlan(
            plan_id="IMP-0046-BLOCK",
            hardenings=[],
            structural_invariants=[],
            residual_risk="CRITICAL",
        ),
        re_verification=attack,
        verdict=AdversarialVerdict(
            status=RedTeamVerdictStatus.HARDEN_REQUIRED,
            iterations_completed=2,
            unresolved_vulnerabilities=["VULN-001"],
            chaos_matrix=[
                ChaosTestCase(
                    case_id="CHAOS-001",
                    vulnerability_id="VULN-001",
                    name="Concurrency fault",
                    injection_trigger="Parallel writes",
                    expected_behavior="Blocked until RLock invariant added",
                    tdd_scenario="test_chaos_concurrency_block",
                )
            ],
            confidence_score=0.5,
        ),
    )
    blocked_state = graph.step_reverify(dialectical_result=blocked_loop, strict_adversarial=True)
    assert blocked_state.phase == "REVERIFY"
    assert blocked_state.error is not None
    assert "HARDEN_REQUIRED" in blocked_state.error


def test_graph_execute_step_walks_real_fsm_until_precondition(tmp_path: Path) -> None:
    """execute_step() advances through real phases and stops honestly at missing preconditions."""
    from corporate_engineer.models import TestResult

    task = TaskInput(
        ticket_id="IMP-0046-WALK",
        description="Walk full FSM via execute_step",
        workspace_path=str(tmp_path),
        max_iterations=12,
    )
    graph = AutonomousEngineeringGraph(
        task=task,
        test_runner=lambda _: TestResult(
            command="pytest", exit_code=1, stdout="failed", stderr="", passed=False
        ),
    )
    visited: list[str] = [graph.state.phase]
    for _ in range(4):
        visited.append(graph.execute_step().phase)

    assert visited == ["PLANNING", "RED_TEAM", "TRANSCENDENCE", "REVERIFY", "TDD"]

    graph.state = graph.state.model_copy(update={"test_files": ["tests/test_x.py"]})
    assert graph.execute_step().phase == "IMPLEMENT"

    stuck = graph.execute_step()
    assert stuck.phase == "IMPLEMENT"
    assert stuck.error is not None and "executor" in stuck.error.lower()

    trace = graph.get_trace_report()
    span_names = {s.name for s in trace.spans}
    assert "dag.node.red_team" in span_names
    assert "dag.node.transcendence" in span_names
    assert "dag.node.reverify" in span_names

    cp_reverify = graph.save_checkpoint()
    reverted = graph.rollback_to_checkpoint(cp_reverify)
    assert reverted.phase == "IMPLEMENT"


def test_run_pipeline_records_adversarial_phases_checkpoints_and_chaos_tdd(tmp_path: Path) -> None:
    """run_pipeline() must execute Red Team -> Transcendence -> Re-Verify FSM phases and feed TDD."""
    task = TaskInput(
        ticket_id="IMP-0046-PIPE",
        description="Criar cliente MCP concorrente com pool de workers sem lock e sem timeout",
        workspace_path=str(tmp_path),
        max_iterations=15,
    )
    from corporate_engineer.models import GateHumanDecision, HumanGateAction
    from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine
    from corporate_engineer.system_one.router import SystemOneRouter

    graph = AutonomousEngineeringGraph(
        task=task,
        router=SystemOneRouter(engine=HeuristicDecisionEngine(), workspace_root=tmp_path),
    )

    def _confirm(advisory):
        return GateHumanDecision(
            gate_phase=advisory.gate_phase,
            action=HumanGateAction.CONFIRM,
            decided_by="test-human",
            rationale="explicit human override for FSM coverage",
        )

    report = graph.run_pipeline(dry_run=True, strict_audit=False, gate_handler=_confirm)

    assert report.status == "DRY_RUN_SIMULATED"
    assert report.final_phase == "AUDIT"
    assert graph.state.adversarial_verdict is not None
    assert len(graph.state.chaos_matrix) >= 1
    assert "RED_TEAM" in graph.state.phase_history
    assert "TRANSCENDENCE" in graph.state.phase_history
    assert "REVERIFY" in graph.state.phase_history
    assert "phase_history" in report.details
    assert "chaos_tdd_scenarios" in report.details
    assert len(report.details["chaos_tdd_scenarios"]) >= 1
    assert any(
        "RED_TEAM" in cp or "REVERIFY" in cp or "TRANSCENDENCE" in cp
        for cp in report.checkpoints_created
    )


def test_dag_phases_mermaid_and_cli_expose_redteam_and_transcendence(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """DAG_PHASES, DAG_TRANSITIONS, fsm_to_mermaid(), and `dag --show-phases` include full phases."""
    for expected in (
        "PLANNING",
        "RED_TEAM",
        "TRANSCENDENCE",
        "REVERIFY",
        "TDD",
        "IMPLEMENT",
        "AUDIT",
        "DELIVER",
    ):
        assert expected in DAG_PHASES

    transition_targets = {(t["from"], t["to"]) for t in DAG_TRANSITIONS}
    assert ("PLANNING", "RED_TEAM") in transition_targets
    assert ("RED_TEAM", "TRANSCENDENCE") in transition_targets
    assert ("TRANSCENDENCE", "REVERIFY") in transition_targets
    assert ("REVERIFY", "TDD") in transition_targets

    mermaid = AutonomousEngineeringGraph.fsm_to_mermaid()
    assert "RED_TEAM" in mermaid
    assert "TRANSCENDENCE" in mermaid
    assert "REVERIFY" in mermaid
    assert "step_red_team" in mermaid
    assert "step_transcend" in mermaid
    assert "step_reverify" in mermaid

    ret = main(["dag", "--show-phases", "--format", "json"])
    assert ret == 0
    payload = json.loads(capsys.readouterr().out)
    assert "RED_TEAM" in payload["phases"]
    assert "TRANSCENDENCE" in payload["phases"]
    assert "REVERIFY" in payload["phases"]


def test_corp_pipeline_orchestrator_and_skill_document_complete_phases() -> None:
    """Both corp-pipeline-orchestrator.md and corp-pipeline/SKILL.md must include full main phases."""
    orchestrator_doc = (
        WORKSPACE_ROOT / ".agents" / "rules" / "corp-pipeline-orchestrator.md"
    ).read_text(encoding="utf-8")
    skill_doc = (WORKSPACE_ROOT / ".agents" / "skills" / "corp-pipeline" / "SKILL.md").read_text(
        encoding="utf-8"
    )

    for doc in (orchestrator_doc, skill_doc):
        lowered = doc.lower()
        assert "1.5" in doc and "red team" in lowered
        assert "1.6" in doc and "transcend" in lowered
        assert "1.7" in doc and (
            "chaos" in lowered or "re-verif" in lowered or "reverif" in lowered
        )
        assert "gate 1" in lowered
        assert "gate 2" in lowered
        assert "phase 0" in lowered or "fase 0" in lowered
        assert "phase 6" in lowered or "fase 6" in lowered


def test_prompt_refiner_maps_dialectic_and_redteam_keywords_to_orchestrator() -> None:
    """ContextAwarePromptRefiner must map Red Team / Transcendence / Dialectic keywords to orchestrator."""
    refiner = ContextAwarePromptRefiner(workspace_path=WORKSPACE_ROOT)
    spec = refiner.refine("Executar Red Team e Transcendence no ciclo dialético")
    assert spec.target_domain == "orchestrator"
    assert any("adversarial.py" in m for m in spec.affected_modules)
