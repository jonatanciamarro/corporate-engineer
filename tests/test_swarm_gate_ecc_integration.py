"""Shift-Left TDD: swarm ativo nos Gates e integracao ECC (IMP-0067 / ADR-060)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from corporate_engineer.models import (
    GateAdvisoryReport,
    GatePhase,
    HumanGateAction,
    SwarmGoalReport,
    SwarmMember,
    TaskInput,
)
from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph
from corporate_engineer.orchestrator.swarm import SwarmCoordinator

REPO_ROOT = Path(__file__).resolve().parent.parent


def _write_agent(workspace: Path, role: str, text: str) -> None:
    target = workspace / ".agents" / "agents" / f"{role}.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8")


def _write_skill(
    workspace: Path, name: str, description: str, body: str = "", library: bool = False
) -> None:
    bucket = "skills-library" if library else "skills"
    target = workspace / ".agents" / bucket / name / "SKILL.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(
        f"---\nname: {name}\ndescription: {description}\n---\n\n{body or description}\n",
        encoding="utf-8",
    )


def _graph(tmp_path: Path) -> AutonomousEngineeringGraph:
    return AutonomousEngineeringGraph(
        task=TaskInput(
            ticket_id="IMP-0067-TEST",
            description="Ativar swarm nos gates e integrar ECC",
            workspace_path=str(tmp_path),
        )
    )


def _advisory(recommended: HumanGateAction) -> GateAdvisoryReport:
    return GateAdvisoryReport(
        gate_phase=GatePhase.GATE_1,
        ticket_id="IMP-0067-TEST",
        recommended_action=recommended,
        physics_and_invariants="i",
        boring_tech_check="b",
        decision_t0="d",
        pareto_summary="p",
        eval_and_redteam_plan="e",
        human_prompt_summary="[GATE 1] Confirmar?",
    )


# --- ECC: contratos de agente ------------------------------------------------


def test_role_contract_loads_ecc_agent(tmp_path: Path) -> None:
    _write_agent(tmp_path, "architect", "# Architect\nValide DTOs Pydantic v2.")
    coordinator = SwarmCoordinator(workspace_path=tmp_path)

    members = coordinator.create_swarm(roles=["architect"])

    assert "Valide DTOs Pydantic v2." in members[0].role_contract


def test_role_contract_falls_back_when_agent_missing(tmp_path: Path) -> None:
    coordinator = SwarmCoordinator(workspace_path=tmp_path)

    members = coordinator.create_swarm(roles=["architect"])

    assert "Arquitetura" in members[0].role_contract
    assert "fallback" in members[0].role_contract.lower()


def test_role_contract_rejects_path_traversal(tmp_path: Path) -> None:
    outside = tmp_path.parent / "evil-agent.md"
    outside.write_text("TOP SECRET OUTSIDE", encoding="utf-8")
    coordinator = SwarmCoordinator(workspace_path=tmp_path)

    members = coordinator.create_swarm(roles=["../../evil-agent"])

    assert "TOP SECRET OUTSIDE" not in members[0].role_contract


# --- ECC: roteamento de skills ----------------------------------------------


def test_skill_routing_injects_top_two(tmp_path: Path) -> None:
    _write_skill(tmp_path, "security-review", "security audit of secrets and permissions")
    _write_skill(tmp_path, "tdd-workflow", "write failing tests before implementation")
    _write_skill(tmp_path, "cooking", "recipes for dinner", library=True)
    coordinator = SwarmCoordinator(workspace_path=tmp_path)

    members = coordinator.create_swarm(roles=["security-reviewer"])

    assert len(members[0].selected_skills) <= 2
    assert "security-review" in members[0].selected_skills
    assert "[SKILL:security-review]" in members[0].role_contract


def test_skill_router_failure_degrades_gracefully(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _BrokenRouter:
        def __init__(self, *args: object, **kwargs: object) -> None:
            raise RuntimeError("router unavailable")

    monkeypatch.setattr("corporate_engineer.orchestrator.swarm.SystemOneSkillRouter", _BrokenRouter)
    coordinator = SwarmCoordinator(workspace_path=tmp_path)

    members = coordinator.create_swarm(roles=["architect"])

    assert members[0].selected_skills == []
    assert "router" in members[0].role_contract.lower()


# --- Gates consumindo o swarm ------------------------------------------------


def test_gate_advisory_records_swarm_consensus(tmp_path: Path) -> None:
    graph = _graph(tmp_path)

    advisory = graph.step_gate_1(topic="revisão de arquitetura", risk_level="MEDIUM")

    assert advisory.swarm_executed is True
    assert advisory.swarm_consensus_summary


@pytest.mark.parametrize(
    ("skipped", "expected"), [(0, HumanGateAction.REPROMPT), (1, HumanGateAction.DENY)]
)
def test_rejected_swarm_downgrades_gate_recommendation(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    skipped: int,
    expected: HumanGateAction,
) -> None:
    def _rejected(self: SwarmCoordinator, *args: object, **kwargs: object) -> SwarmGoalReport:
        return SwarmGoalReport(
            goal="g",
            swarm_name="s",
            total_agents=3,
            skipped_tasks=skipped,
            aggregated_consensus="REJECTED: pareceres reprovados.",
            results=[],
        )

    monkeypatch.setattr(SwarmCoordinator, "run_consensus", _rejected)
    graph = _graph(tmp_path)

    advisory = graph.step_gate_1(topic="x", risk_level="MEDIUM")

    assert advisory.recommended_action == expected


def test_auto_approve_never_confirms_reprompt(tmp_path: Path) -> None:
    graph = _graph(tmp_path)

    decision = graph._evaluate_gate_handler(
        _advisory(HumanGateAction.REPROMPT), None, [], allow_auto_approve=True
    )

    assert decision.action == HumanGateAction.DENY
    assert decision.auto_approved is False


def test_consensus_never_approves_with_skipped_role(tmp_path: Path) -> None:
    coordinator = SwarmCoordinator(workspace_path=tmp_path)

    report = coordinator.run_consensus("x", reviewer_roles=["tdd-guide"])

    assert "APPROVED" not in report.aggregated_consensus


# --- Prompts MCP -------------------------------------------------------------


def test_mcp_prompts_list_and_get() -> None:
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer

    server = CorporateEngineerMCPServer(workspace_root=REPO_ROOT, allow_mutations=False)

    listed = server.handle_request({"jsonrpc": "2.0", "id": 1, "method": "prompts/list"})
    assert listed is not None
    names = [prompt["name"] for prompt in listed["result"]["prompts"]]
    assert len(names) == 8
    assert "corp-pipeline" in names

    fetched = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "prompts/get",
            "params": {"name": "corp-pipeline", "arguments": {"task": "Sprint 7"}},
        }
    )
    assert fetched is not None
    text = fetched["result"]["messages"][0]["content"]["text"]
    assert "pipeline" in text.lower()
    assert "Sprint 7" in text

    escaped = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "prompts/get",
            "params": {"name": "../../etc/passwd"},
        }
    )
    assert escaped is not None and "error" in escaped


# --- Concorrência e contratos ------------------------------------------------


def test_concurrent_swarm_reviews_are_thread_safe(tmp_path: Path) -> None:
    (tmp_path / "safe.py").write_text("x = 1\n", encoding="utf-8")
    coordinator = SwarmCoordinator(workspace_path=tmp_path)

    with ThreadPoolExecutor(max_workers=8) as pool:
        reports = list(
            pool.map(
                lambda _: coordinator.run_consensus("x", reviewer_roles=["security-reviewer"]),
                range(8),
            )
        )

    assert len(reports) == 8


def test_new_dto_defaults_are_backward_compatible() -> None:
    member = SwarmMember(agent_id="a", role="architect", task_prompt="")
    assert member.role_contract == ""
    assert member.selected_skills == []
    advisory = _advisory(HumanGateAction.CONFIRM)
    assert advisory.swarm_executed is False
    assert advisory.swarm_consensus_summary == ""
    assert advisory.swarm_roles_skipped == 0
