"""
Shift-Left TDD suite for ADR-053:
- Phase 0 ordering: (a) prompt refiner -> (b) context injection -> (c) o-que-voce-faria.
- Staff Mentor must always be attached to Gate 1 and Gate 2 advisories.
"""

from __future__ import annotations

from pathlib import Path

import pytest

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent


def test_phase0_orders_refiner_context_then_o_que_voce_faria(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Phase 0 must run refiner, then context injection, then o-que-voce-faria."""
    from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator
    from corporate_engineer.orchestrator.frontier_advisor import FrontierStaffAdvisorEngine
    from corporate_engineer.orchestrator.staff_mentor import StaffMentorEngine
    from corporate_engineer.prompt.refiner import ContextAwarePromptRefiner
    from corporate_engineer.quality.doctor import EnvironmentDoctor

    order: list[str] = []
    doctor_kwargs: dict[str, object] = {}

    original_refine = ContextAwarePromptRefiner.refine
    original_doctor = EnvironmentDoctor.run
    original_advise = FrontierStaffAdvisorEngine.advise_gate_1
    original_mentor = StaffMentorEngine.build_brief

    def spy_refine(self, prompt, **kwargs):  # type: ignore[no-untyped-def]
        order.append("refiner")
        return original_refine(self, prompt, **kwargs)

    def spy_doctor(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        order.append("context")
        doctor_kwargs.update(kwargs)
        return original_doctor(self, *args, **kwargs)

    def spy_advise(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        order.append("o-que-voce-faria")
        return original_advise(self, *args, **kwargs)

    def spy_mentor(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        order.append("mentor")
        return original_mentor(self, *args, **kwargs)

    monkeypatch.setattr(ContextAwarePromptRefiner, "refine", spy_refine)
    monkeypatch.setattr(EnvironmentDoctor, "run", spy_doctor)
    monkeypatch.setattr(FrontierStaffAdvisorEngine, "advise_gate_1", spy_advise)
    monkeypatch.setattr(StaffMentorEngine, "build_brief", spy_mentor)

    anticipator = ProactiveAnticipator(workspace_path=tmp_path)
    anticipator.anticipate("Implementar circuit breaker no servidor MCP")

    assert "refiner" in order
    assert "context" in order
    assert "o-que-voce-faria" in order
    assert order.index("refiner") < order.index("context") < order.index("o-que-voce-faria")
    # The mentor teaches the already-issued decision, so it must come after the advisor.
    assert order.index("o-que-voce-faria") < order.index("mentor")
    # Resolution-First: the live hook must allow SAFE_LOCAL remediation.
    assert doctor_kwargs.get("fix") is True


def test_gate_advisory_mentor_summary_defaults_empty_for_backward_compatibility() -> None:
    """Older GateAdvisoryReport constructions must remain valid without mentor_summary."""
    from corporate_engineer.models import (
        GateAdvisoryReport,
        GatePhase,
        HumanGateAction,
    )

    report = GateAdvisoryReport(
        gate_phase=GatePhase.GATE_1,
        ticket_id="ADR-053",
        recommended_action=HumanGateAction.CONFIRM,
        physics_and_invariants="invariant",
        boring_tech_check="baseline",
        decision_t0="decision",
        pareto_summary="pareto",
        eval_and_redteam_plan="plan",
        human_prompt_summary="Confirmar?",
    )
    assert report.mentor_summary == ""


def test_pre_invocation_preview_exposes_phase0_order(tmp_path: Path) -> None:
    """The compact preview must make the ordered Phase 0 visible (ref -> ctx -> oqvf)."""
    from corporate_engineer.orchestrator.hooks_runner import generate_pre_invocation_hook_output

    output = generate_pre_invocation_hook_output(
        {
            "invocationNum": 1,
            "lastUserInput": "Implementar circuit breaker no servidor MCP",
        },
        workspace_root=tmp_path,
    )
    message = output["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert len(message) <= 300
    assert "PIPE:0(ref->ctx->oqvf)" in message


def test_degraded_environment_does_not_elevate_operational_risk(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A DEGRADED host (e.g. CI without onnxruntime) must not turn `pytest` into MEDIUM."""
    from corporate_engineer.models import EnvironmentDoctorReport
    from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator
    from corporate_engineer.quality.doctor import EnvironmentDoctor

    monkeypatch.setattr(
        EnvironmentDoctor,
        "run",
        lambda self, **kwargs: EnvironmentDoctorReport(
            workspace_root=str(tmp_path), overall_status="DEGRADED"
        ),
    )
    plan = ProactiveAnticipator(workspace_path=tmp_path).anticipate("pytest")
    assert plan.risk_level == "LOW"


def test_refiner_consumes_injected_context() -> None:
    """extra_context must reach the metaprompt instead of being silently dropped."""
    from corporate_engineer.prompt.refiner import ContextAwarePromptRefiner

    refiner = ContextAwarePromptRefiner(workspace_path=WORKSPACE_ROOT)
    spec = refiner.refine(
        "Implementar circuit breaker no servidor MCP",
        extra_context={"environment": "ENV:DEGRADED(1)"},
    )
    assert "## Injected Context" in spec.metaprompt
    assert "ENV:DEGRADED(1)" in spec.metaprompt


def test_low_risk_bypass_skips_frontier_advisor(tmp_path: Path) -> None:
    """When Gate 1 is bypassed (LOW/operational), o-que-voce-faria must not run needlessly."""
    from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator

    anticipator = ProactiveAnticipator(workspace_path=tmp_path)
    plan = anticipator.anticipate("git status")
    assert plan.risk_level == "LOW"
    assert plan.frontier_advisory is None
    assert plan.frontier_advisory_summary == ""


def test_gate_2_advisory_is_skipped_when_audit_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Gate 2 must not emit a CONFIRM advisory right before returning AUDIT_FAILED."""
    from corporate_engineer.models import TaskInput
    from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph

    graph = AutonomousEngineeringGraph(
        task=TaskInput(
            ticket_id="ADR-053-AUDIT",
            description="Falha de auditoria antes do Gate 2",
            workspace_path=str(tmp_path),
            max_iterations=20,
        )
    )
    monkeypatch.setattr(graph.quality_runner, "run_secret_scan", lambda: {"passed": False})
    report = graph.run_pipeline(dry_run=True, strict_audit=False, auto_approve_gates=True)
    assert report.status == "FAILED"
    assert "gate_2_advisory" not in report.details


def test_gate_2_receives_real_wiring_evidence(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Even outside strict mode, the Gate 2 advisor must see the real wiring result."""
    from corporate_engineer.models import TaskInput
    from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph

    graph = AutonomousEngineeringGraph(
        task=TaskInput(
            ticket_id="ADR-053-WIRING",
            description="Evidência real de wiring no Gate 2",
            workspace_path=str(tmp_path),
            max_iterations=20,
        )
    )
    monkeypatch.setattr(graph.quality_runner, "run_wiring_audit", lambda: {"passed": False})
    captured: dict[str, object] = {}
    original = graph.step_gate_2

    def spy(**kwargs):  # type: ignore[no-untyped-def]
        captured.update(kwargs)
        return original(**kwargs)

    monkeypatch.setattr(graph, "step_gate_2", spy)
    graph.run_pipeline(dry_run=True, strict_audit=False, auto_approve_gates=True)
    assert captured.get("wiring_passed") is False


def test_gate_1_and_gate_2_always_attach_staff_mentor(tmp_path: Path) -> None:
    """Both gates must record a Staff Mentor brief, not only the frontier advisor."""
    from corporate_engineer.models import TaskInput
    from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph

    graph = AutonomousEngineeringGraph(
        task=TaskInput(
            ticket_id="ADR-053",
            description="Ajustar ordem da fase 0 e mentor nos gates",
            workspace_path=str(tmp_path),
            max_iterations=5,
        )
    )

    g1 = graph.step_gate_1(topic="Fase 0 e Gate 1", risk_level="MEDIUM")
    assert g1.mentor_summary.startswith("MENTOR:")
    assert graph.state.gate_1_advisory is not None
    assert graph.state.gate_1_advisory.mentor_summary.startswith("MENTOR:")
    assert "gate_1_mentor" in graph.state.contracts

    g2 = graph.step_gate_2(topic="Entrega no Gate 2", risk_level="MEDIUM", audit_passed=True)
    assert g2.mentor_summary.startswith("MENTOR:")
    assert graph.state.gate_2_advisory is not None
    assert graph.state.gate_2_advisory.mentor_summary.startswith("MENTOR:")
    assert "gate_2_mentor" in graph.state.contracts
