"""
Shift-Left TDD suite for IMP-0059 / ADR-049:
- Skill `o-que-voce-faria` (DAILY) & subagent `frontier-staff-advisor`
- `FrontierStaffAdvisorEngine` & `_FrozenDTO` gate contracts
- Automatic Gate 1 & Gate 2 execution in `AutonomousEngineeringGraph`
  (CONFIRM, DENY fail-closed, bounded REPROMPT, Chaos handler crash)
- Full 6-link auto-wiring + live loop reachability (PreInvocation, Swarm, MCP, CLI, PromptRefiner, Exports)
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent


def test_gate_advisory_dtos_are_frozen_and_backward_compatible() -> None:
    """Gate advisory contracts must inherit _FrozenDTO and extend AgentState/AnticipationPlan safely."""
    from corporate_engineer.models import (
        AgentState,
        AnticipationPlan,
        AnticipationStep,
        GateAdvisoryReport,
        GateHumanDecision,
        GatePhase,
        HumanGateAction,
        TaskInput,
    )

    report = GateAdvisoryReport(
        gate_phase=GatePhase.GATE_1,
        ticket_id="IMP-0059",
        agency_degree=1,
        recommended_action=HumanGateAction.CONFIRM,
        physics_and_invariants="Gargalo de verificacao deterministica; blast radius 3 modulos.",
        boring_tech_check="Degrau 0/1 resolve parser e triagem sem LLM.",
        decision_t0="Eu construiria motor deterministico local + gate_handler plugavel.",
        pareto_summary="Degrau 1 domina enxame multi-agente em custo e confiabilidade.",
        falsification_triggers=["Se recall AST < 80%, migrar para indice hibrido."],
        eval_and_redteam_plan="TDD RED->GREEN com chaos fail-closed e holdout.",
        epistemic_labels=["[PRIMEIROS PRINCÍPIOS]"],
        evidence_files=["src/corporate_engineer/orchestrator/graph.py"],
        human_prompt_summary="Confirmar Gate 1 para iniciar TDD RED?",
    )
    with pytest.raises(ValidationError):
        report.agency_degree = 4  # type: ignore[misc]

    decision = GateHumanDecision(
        gate_phase=GatePhase.GATE_1,
        action=HumanGateAction.CONFIRM,
        rationale="Aprovado no Gate 1",
    )
    with pytest.raises(ValidationError):
        decision.action = HumanGateAction.DENY  # type: ignore[misc]

    task = TaskInput(ticket_id="IMP-0059", description="Test state", workspace_path=".")
    state = AgentState(task=task)
    assert state.gate_1_advisory is None
    assert state.gate_2_advisory is None
    assert state.gate_history == []

    step = AnticipationStep(step_index=1, phase="TDD", action="Write test", rationale="RED first")
    plan = AnticipationPlan(raw_prompt="test", step_immediate_1=step, step_subsequent_2=step)
    assert plan.frontier_advisory is None
    assert plan.frontier_advisory_summary == ""


def test_skill_o_que_voce_faria_and_subagent_installed_and_registered() -> None:
    """Skill o-que-voce-faria, subagent frontier-staff-advisor, registries and rules must align."""
    skill_dir = WORKSPACE_ROOT / ".agents" / "skills" / "o-que-voce-faria"
    assert (skill_dir / "SKILL.md").is_file()
    for ref_name in (
        "decision-matrices.md",
        "failure-taxonomy.md",
        "eval-and-redteam.md",
        "anti-patterns.md",
    ):
        assert (skill_dir / "references" / ref_name).is_file()
    assert (skill_dir / "examples" / "worked-dilemmas.md").is_file()

    skill_text = (skill_dir / "SKILL.md").read_text(encoding="utf-8").lower()
    assert "o-que-voce-faria" in skill_text
    assert "pareto" in skill_text
    assert "falsifica" in skill_text

    persona_path = WORKSPACE_ROOT / ".agents" / "agents" / "frontier-staff-advisor.md"
    assert persona_path.is_file()
    persona_text = persona_path.read_text(encoding="utf-8").lower()
    assert "o-que-voce-faria" in persona_text
    assert "gate 1" in persona_text
    assert "gate 2" in persona_text

    agent_registry = (WORKSPACE_ROOT / ".agents" / "orchestration" / "agent-registry.md").read_text(
        encoding="utf-8"
    )
    assert "frontier-staff-advisor" in agent_registry

    skills_registry = (
        WORKSPACE_ROOT / ".agents" / "orchestration" / "skills-registry.md"
    ).read_text(encoding="utf-8")
    assert "o-que-voce-faria" in skills_registry

    orch_rule = (WORKSPACE_ROOT / ".agents" / "rules" / "corp-pipeline-orchestrator.md").read_text(
        encoding="utf-8"
    )
    pipeline_skill = (
        WORKSPACE_ROOT / ".agents" / "skills" / "corp-pipeline" / "SKILL.md"
    ).read_text(encoding="utf-8")
    assert "frontier-staff-advisor" in orch_rule
    assert "frontier-staff-advisor" in pipeline_skill


def test_frontier_advisor_engine_generates_gate_1_and_gate_2_reports(tmp_path: Path) -> None:
    """FrontierStaffAdvisorEngine must synthesize Gate 1 and Gate 2 reports anchored in evidence."""
    from corporate_engineer.models import GatePhase, HumanGateAction
    from corporate_engineer.orchestrator.frontier_advisor import FrontierStaffAdvisorEngine

    sample = tmp_path / "src" / "app.py"
    sample.parent.mkdir(parents=True, exist_ok=True)
    sample.write_text("def handle() -> int:\n    return 1\n", encoding="utf-8")

    engine = FrontierStaffAdvisorEngine(workspace_root=tmp_path)
    g1 = engine.advise_gate_1(
        ticket_id="IMP-0059",
        topic="Integrar advisor automatico nos Gates 1 e 2 do pipeline principal",
        risk_level="HIGH",
        target_files=["src/app.py"],
    )
    assert g1.gate_phase == GatePhase.GATE_1
    assert 0 <= g1.agency_degree <= 4
    assert g1.recommended_action == HumanGateAction.CONFIRM
    assert "src/app.py" in g1.evidence_files
    assert len(g1.falsification_triggers) >= 2
    assert g1.human_prompt_summary

    g2_fail = engine.advise_gate_2(
        ticket_id="IMP-0059",
        topic="Entrega final",
        audit_passed=False,
        risk_level="HIGH",
        target_files=["src/app.py"],
    )
    assert g2_fail.gate_phase == GatePhase.GATE_2
    assert g2_fail.recommended_action == HumanGateAction.DENY

    g2_ok = engine.advise_gate_2(
        ticket_id="IMP-0059",
        topic="Entrega final",
        audit_passed=True,
        risk_level="HIGH",
        target_files=["src/app.py"],
    )
    assert g2_ok.recommended_action == HumanGateAction.CONFIRM


def test_graph_run_pipeline_executes_gates_1_and_2_with_confirm_and_deny(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """AutonomousEngineeringGraph must run Gate 1 & Gate 2 automatically and fail-closed on DENY."""
    from corporate_engineer import git_utils
    from corporate_engineer.models import (
        GateAdvisoryReport,
        GateHumanDecision,
        GatePhase,
        HumanGateAction,
        TaskInput,
    )
    from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph

    pr_calls: list[str] = []

    def _fake_pr(**_kwargs: object) -> str:
        pr_calls.append("called")
        return "https://example.test/pr/1"

    monkeypatch.setattr(git_utils, "generate_pr_url", _fake_pr)

    seen_gates: list[GatePhase] = []

    def confirm_all(advisory: GateAdvisoryReport) -> GateHumanDecision:
        seen_gates.append(advisory.gate_phase)
        return GateHumanDecision(gate_phase=advisory.gate_phase, action=HumanGateAction.CONFIRM)

    from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine
    from corporate_engineer.system_one.router import SystemOneRouter

    router = SystemOneRouter(engine=HeuristicDecisionEngine(), workspace_root=tmp_path)
    task = TaskInput(
        ticket_id="IMP-0059-OK",
        description="Adicionar gate advisor ao pipeline principal",
        workspace_path=str(tmp_path),
        max_iterations=20,
    )
    graph = AutonomousEngineeringGraph(task=task, router=router)
    ok_report = graph.run_pipeline(dry_run=True, strict_audit=False, gate_handler=confirm_all)
    assert ok_report.status == "DRY_RUN_SIMULATED"
    assert seen_gates == [GatePhase.GATE_1, GatePhase.GATE_2]
    assert graph.state.gate_1_advisory is not None
    assert graph.state.gate_2_advisory is not None
    assert len(graph.state.gate_history) == 2
    assert "gate_1_advisory" in ok_report.details
    assert "gate_2_advisory" in ok_report.details
    assert len(pr_calls) == 1

    # DENY at Gate 1 blocks before TDD/IMPLEMENT/Gate 2
    def deny_gate_1(advisory: GateAdvisoryReport) -> GateHumanDecision:
        return GateHumanDecision(
            gate_phase=advisory.gate_phase,
            action=HumanGateAction.DENY,
            rationale="Escopo rejeitado no Gate 1",
        )

    g1_deny = AutonomousEngineeringGraph(
        task=TaskInput(
            ticket_id="IMP-0059-G1D",
            description="Negar Gate 1",
            workspace_path=str(tmp_path),
            max_iterations=20,
        ),
        router=router,
    )
    rep_g1 = g1_deny.run_pipeline(dry_run=True, strict_audit=False, gate_handler=deny_gate_1)
    assert rep_g1.status == "GATE_1_DENIED"
    assert rep_g1.final_phase == "GATE_1"
    assert g1_deny.state.needs_human_approval is True
    assert g1_deny.state.gate_2_advisory is None
    assert rep_g1.code_changes_count == 0
    assert len(pr_calls) == 1

    # DENY at Gate 2 blocks DELIVER and remote PR URL generation
    def deny_gate_2(advisory: GateAdvisoryReport) -> GateHumanDecision:
        action = (
            HumanGateAction.CONFIRM
            if advisory.gate_phase == GatePhase.GATE_1
            else HumanGateAction.DENY
        )
        return GateHumanDecision(gate_phase=advisory.gate_phase, action=action)

    g2_deny = AutonomousEngineeringGraph(
        task=TaskInput(
            ticket_id="IMP-0059-G2D",
            description="Negar Gate 2",
            workspace_path=str(tmp_path),
            max_iterations=20,
        ),
        router=router,
    )
    rep_g2 = g2_deny.run_pipeline(dry_run=True, strict_audit=False, gate_handler=deny_gate_2)
    assert rep_g2.status == "GATE_2_DENIED"
    assert rep_g2.final_phase == "GATE_2"
    assert g2_deny.state.needs_human_approval is True
    assert len(pr_calls) == 1


def test_graph_gate_reprompt_bounded_and_chaos_handler_exception_fail_closed(
    tmp_path: Path,
) -> None:
    """CHAOS: REPROMPT must respect max_reprompts and handler exceptions must fail-closed."""
    from corporate_engineer.models import (
        GateAdvisoryReport,
        GateHumanDecision,
        GatePhase,
        HumanGateAction,
        TaskInput,
    )
    from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph

    # 1. REPROMPT once with new_prompt, then CONFIRM
    calls = 0

    def reprompt_once(advisory: GateAdvisoryReport) -> GateHumanDecision:
        nonlocal calls
        calls += 1
        if advisory.gate_phase == GatePhase.GATE_1 and calls == 1:
            return GateHumanDecision(
                gate_phase=GatePhase.GATE_1,
                action=HumanGateAction.REPROMPT,
                new_prompt="Usar abordagem Degrau 0 deterministica sem multi-agente",
            )
        return GateHumanDecision(gate_phase=advisory.gate_phase, action=HumanGateAction.CONFIRM)

    from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine
    from corporate_engineer.system_one.router import SystemOneRouter

    router = SystemOneRouter(engine=HeuristicDecisionEngine(), workspace_root=tmp_path)
    g_reprompt = AutonomousEngineeringGraph(
        task=TaskInput(
            ticket_id="IMP-0059-RP",
            description="Prompt inicial",
            workspace_path=str(tmp_path),
            max_iterations=25,
        ),
        router=router,
    )
    rep_ok = g_reprompt.run_pipeline(
        dry_run=True, strict_audit=False, gate_handler=reprompt_once, max_reprompts=2
    )
    assert rep_ok.status == "DRY_RUN_SIMULATED"
    assert "Degrau 0 deterministica" in (g_reprompt.state.plan or "")

    # 2. Infinite REPROMPT hits max_reprompts limit safely
    def always_reprompt(advisory: GateAdvisoryReport) -> GateHumanDecision:
        return GateHumanDecision(
            gate_phase=advisory.gate_phase,
            action=HumanGateAction.REPROMPT,
            new_prompt="Outro ajuste",
        )

    g_limit = AutonomousEngineeringGraph(
        task=TaskInput(
            ticket_id="IMP-0059-LIM",
            description="Loop reprompt",
            workspace_path=str(tmp_path),
            max_iterations=25,
        ),
        router=router,
    )
    rep_lim = g_limit.run_pipeline(
        dry_run=True, strict_audit=False, gate_handler=always_reprompt, max_reprompts=2
    )
    assert rep_lim.status == "GATE_REPROMPT_LIMIT"
    assert g_limit.state.needs_human_approval is True

    # 3. Crash inside gate_handler fails closed (never auto-approves)
    def crashing_handler(_advisory: GateAdvisoryReport) -> GateHumanDecision:
        raise RuntimeError("gate callback crashed")

    g_crash = AutonomousEngineeringGraph(
        task=TaskInput(
            ticket_id="IMP-0059-CRASH",
            description="Chaos gate crash",
            workspace_path=str(tmp_path),
            max_iterations=20,
        ),
        router=router,
    )
    rep_crash = g_crash.run_pipeline(
        dry_run=True, strict_audit=False, gate_handler=crashing_handler
    )
    assert rep_crash.status == "GATE_1_DENIED"
    assert g_crash.state.needs_human_approval is True


def test_swarm_coordinator_executes_frontier_staff_advisor_deterministically(
    tmp_path: Path,
) -> None:
    """SwarmCoordinator must run frontier-staff-advisor deterministically without SKIPPED."""
    from corporate_engineer.models import SwarmMember
    from corporate_engineer.orchestrator.swarm import SwarmCoordinator

    coordinator = SwarmCoordinator(workspace_path=tmp_path)
    member = SwarmMember(
        agent_id="adv-01",
        role="frontier-staff-advisor",
        task_prompt="Emitir parecer o-que-voce-faria para Gate 1",
    )
    result = coordinator.dispatch_task(member, "Avaliar arquitetura de cache SHA-256")
    assert result.status == "COMPLETED"
    assert "Degrau" in result.output or "CONFIRMAR" in result.output or "CONFIRM" in result.output


def test_pre_invocation_hook_and_anticipator_include_frontier_advisory(tmp_path: Path) -> None:
    """ProactiveAnticipator and PreInvocation turn 1 hook must include compact frontier advisory."""
    from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator
    from corporate_engineer.orchestrator.hooks_runner import generate_pre_invocation_hook_output
    from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine
    from corporate_engineer.system_one.router import SystemOneRouter

    anticipator = ProactiveAnticipator(
        workspace_path=tmp_path,
        router=SystemOneRouter(engine=HeuristicDecisionEngine(), workspace_root=tmp_path),
    )
    plan = anticipator.anticipate("Implementar circuit breaker no servidor MCP")
    assert plan.frontier_advisory is not None
    assert plan.frontier_advisory_summary.startswith("ADV:")

    turn1 = generate_pre_invocation_hook_output(
        {"invocationNum": 1, "lastUserInput": "Implementar circuit breaker no servidor MCP"},
        workspace_root=tmp_path,
    )
    msg = turn1["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert len(msg) <= 300
    assert "ADV:" in msg


def test_mcp_server_exposes_read_only_frontier_advise_and_blocks_traversal(
    tmp_path: Path,
) -> None:
    """MCP server must expose read-only frontier_advise tool with strict path confinement."""
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer

    mod = tmp_path / "service.py"
    mod.write_text("def run() -> bool:\n    return True\n", encoding="utf-8")

    server = CorporateEngineerMCPServer(workspace_root=tmp_path, allow_mutations=False)
    tools = {t["name"]: t for t in server.list_tools()}
    assert "frontier_advise" in tools
    assert "frontier_advise" in server.get_capabilities().registered_tools

    requests = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "frontier_advise",
                "arguments": {
                    "topic": "Decidir entre agente unico ou enxame multi-agente",
                    "gate_phase": "GATE_1",
                    "risk_level": "HIGH",
                    "target_files": ["service.py"],
                },
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "frontier_advise",
                "arguments": {
                    "topic": "Traversal",
                    "target_files": ["../../etc/passwd"],
                },
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "frontier_advise",
                "arguments": {"topic": "   "},
            },
        },
    ]
    stdin_buf = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
    stdout_buf = io.StringIO()
    assert server.serve(stdin=stdin_buf, stdout=stdout_buf) == 0

    responses = {
        resp["id"]: resp
        for resp in (json.loads(line) for line in stdout_buf.getvalue().splitlines() if line)
    }
    ok_res = responses[1]["result"]
    assert ok_res["isError"] is False
    payload = json.loads(ok_res["content"][0]["text"])
    assert payload["gate_phase"] == "GATE_1"
    assert payload["recommended_action"] in ("CONFIRM", "DENY", "REPROMPT")

    assert responses[2]["result"]["isError"] is True
    assert responses[3]["result"]["isError"] is True


def test_cli_gate_advise_exports_and_prompt_refiner_wiring(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Verify exports, PromptRefiner domain mapping, and CLI gate-advise command."""
    import corporate_engineer
    import corporate_engineer.orchestrator as orch_pkg
    from corporate_engineer.cli.main import main as cli_main
    from corporate_engineer.prompt.refiner import ContextAwarePromptRefiner

    assert hasattr(corporate_engineer, "FrontierStaffAdvisorEngine")
    assert hasattr(orch_pkg, "FrontierStaffAdvisorEngine")
    assert "advisor" in ContextAwarePromptRefiner.DOMAIN_KEYWORDS
    assert (
        "src/corporate_engineer/orchestrator/frontier_advisor.py"
        in ContextAwarePromptRefiner.DOMAIN_KEYWORDS["advisor"]["modules"]
    )

    rc = cli_main(
        [
            "gate-advise",
            "Avaliar arquitetura RAG vs AST para monorepo",
            "--gate",
            "GATE_1",
            "--risk-level",
            "HIGH",
            "--workspace",
            str(tmp_path),
            "--format",
            "json",
        ]
    )
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["gate_phase"] == "GATE_1"
    assert payload["recommended_action"] in ("CONFIRM", "DENY", "REPROMPT")
