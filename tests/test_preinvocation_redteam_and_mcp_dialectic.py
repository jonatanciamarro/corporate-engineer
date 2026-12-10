"""
Shift-Left TDD suite for IMP-0043:
Automatic Red Team + Architecture Transcendence in PreInvocation Hook,
ProactiveAnticipator medium/high risk planning, and MCP Server `dialectic` tool.
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent


def test_anticipation_plan_supports_optional_adversarial_verdict_frozen() -> None:
    """AnticipationPlan must expose frozen adversarial_verdict and dialectical_summary fields."""
    from corporate_engineer.models import (
        AdversarialVerdict,
        AnticipationPlan,
        AnticipationStep,
        RedTeamVerdictStatus,
    )

    step1 = AnticipationStep(step_index=1, phase="CONTRACT/TDD", action="Write RED test")
    step2 = AnticipationStep(step_index=2, phase="IMPLEMENT/AUDIT", action="Implement & audit")
    verdict = AdversarialVerdict(
        status=RedTeamVerdictStatus.VERIFIED,
        iterations_completed=1,
        confidence_score=0.98,
    )
    plan = AnticipationPlan(
        raw_prompt="Implementar worker pool MCP",
        target_domain="mcp",
        risk_level="HIGH",
        step_immediate_1=step1,
        step_subsequent_2=step2,
        adversarial_verdict=verdict,
        dialectical_summary="VERIFIED (vulns=1, chaos=1)",
    )
    assert plan.adversarial_verdict is not None
    assert plan.adversarial_verdict.status == RedTeamVerdictStatus.VERIFIED
    assert "VERIFIED" in plan.dialectical_summary

    with pytest.raises(ValidationError):
        plan.dialectical_summary = "mutated"  # type: ignore[misc]


def test_proactive_anticipator_runs_redteam_and_transcendence_for_medium_high_risk(
    tmp_path: Path,
) -> None:
    """Medium/high risk prompts must trigger Red Team 1.5 -> Transcendence 1.6 -> Re-Verify 1.7."""
    from corporate_engineer.models import RedTeamVerdictStatus
    from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator
    from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine
    from corporate_engineer.system_one.router import SystemOneRouter

    anticipator = ProactiveAnticipator(
        workspace_path=tmp_path,
        router=SystemOneRouter(engine=HeuristicDecisionEngine(), workspace_root=tmp_path),
    )
    plan = anticipator.anticipate(
        "Criar pool de workers com threads sem controle de lock e endpoint MCP sem timeout"
    )

    assert plan.risk_level in ("MEDIUM", "HIGH")
    assert plan.adversarial_verdict is not None
    assert plan.adversarial_verdict.bypassed is False
    # IMP-0060 / ADR-055: template-only proposals cannot self-certify.
    assert plan.adversarial_verdict.status == RedTeamVerdictStatus.HARDEN_REQUIRED
    assert len(plan.adversarial_verdict.chaos_matrix) >= 1
    assert "RT:" in plan.dialectical_summary

    md = anticipator.format_markdown(plan)
    assert "Red Team" in md or "Dialético" in md


def test_proactive_anticipator_bypasses_redteam_for_low_risk(tmp_path: Path) -> None:
    """Low-risk operational commands must fast-path bypass the adversarial loop."""
    from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator
    from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine
    from corporate_engineer.system_one.router import SystemOneRouter

    anticipator = ProactiveAnticipator(
        workspace_path=tmp_path,
        router=SystemOneRouter(engine=HeuristicDecisionEngine(), workspace_root=tmp_path),
    )
    plan = anticipator.anticipate("pytest")

    assert plan.risk_level == "LOW"
    assert plan.adversarial_verdict is None or plan.adversarial_verdict.bypassed is True


def test_pre_invocation_hook_runs_redteam_compact_on_medium_high_risk(tmp_path: Path) -> None:
    """Turn-1 PreInvocation must include compact RT verdict within <= 300 chars on medium/high risk."""
    from corporate_engineer.orchestrator.hooks_runner import generate_pre_invocation_hook_output

    output = generate_pre_invocation_hook_output(
        {
            "lastUserInput": (
                "Criar cliente MCP com threads sem controle de lock e chamada sem timeout"
            ),
            "invocationNum": 1,
            "workspacePaths": [str(tmp_path)],
        },
        workspace_root=tmp_path,
    )

    assert "injectSteps" in output
    sys_msg = output["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert len(sys_msg) <= 300
    assert "CORP-PIPELINE" in sys_msg
    assert "RT:VERIFIED(" in sys_msg or "RT:HARDEN_REQUIRED(" in sys_msg
    assert "v=" in sys_msg and "c=" in sys_msg


def test_pre_invocation_hook_skips_redteam_on_turn_gt_1_and_low_risk(tmp_path: Path) -> None:
    """Turn > 1 returns {} and turn-1 low-risk bypasses Red Team noise."""
    from corporate_engineer.orchestrator.hooks_runner import generate_pre_invocation_hook_output

    turn2 = generate_pre_invocation_hook_output(
        {
            "lastUserInput": "Criar cliente MCP com threads sem controle de lock",
            "invocationNum": 2,
        },
        workspace_root=tmp_path,
    )
    assert turn2 == {}

    low_turn1 = generate_pre_invocation_hook_output(
        {"lastUserInput": "pytest", "invocationNum": 1},
        workspace_root=tmp_path,
    )
    sys_msg = low_turn1["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert len(sys_msg) <= 300
    assert "RT:VERIFIED" not in sys_msg


def test_mcp_server_exposes_and_executes_read_only_dialectic_tool(tmp_path: Path) -> None:
    """CorporateEngineerMCPServer must expose `dialectic` in read-only mode and return Chaos Matrix."""
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer

    server = CorporateEngineerMCPServer(workspace_root=tmp_path, allow_mutations=False)
    tools = {t["name"] for t in server.list_tools()}
    assert "dialectic" in tools
    assert "dialectic" in server.get_capabilities().registered_tools

    requests = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "dialectic",
                "arguments": {
                    "plan_id": "TEST-IMP-0043",
                    "plan_text": "Worker pool com threads sem controle de lock e sem fallback",
                    "risk_level": "HIGH",
                },
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {"name": "dialectic", "arguments": {"plan_text": "   "}},
        },
    ]
    stdin_buf = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
    stdout_buf = io.StringIO()
    assert server.serve(stdin=stdin_buf, stdout=stdout_buf) == 0

    responses = {
        resp["id"]: resp
        for resp in (
            json.loads(line) for line in stdout_buf.getvalue().splitlines() if line.strip()
        )
    }

    ok_res = responses[1]["result"]
    assert ok_res["isError"] is False
    payload = json.loads(ok_res["content"][0]["text"])
    # IMP-0060 / ADR-055: a template-only plan is blocked instead of sealed.
    assert payload["verdict"]["status"] == "HARDEN_REQUIRED"
    assert payload["initial_attack"]["total_vulnerabilities"] >= 1
    assert len(payload["transcendence"]["structural_invariants"]) >= 1
    assert len(payload["verdict"]["chaos_matrix"]) >= 1

    err_res = responses[2]["result"]
    assert err_res["isError"] is True


def test_planning_protocol_documents_couple_dialectic_for_medium_high_risk() -> None:
    """Corp-Pipeline rules and planning protocols must mandate dialectic check on MEDIUM/HIGH risk."""
    orchestrator_rule = (
        WORKSPACE_ROOT / ".agents" / "rules" / "corp-pipeline-orchestrator.md"
    ).read_text(encoding="utf-8")
    plan_workflow = (WORKSPACE_ROOT / ".agents" / "workflows" / "plan.md").read_text(
        encoding="utf-8"
    )
    plan_v2_skill = (WORKSPACE_ROOT / ".agents" / "skills" / "plan_v2" / "SKILL.md").read_text(
        encoding="utf-8"
    )

    assert "dialectic" in orchestrator_rule.lower()
    assert "dialectic" in plan_workflow.lower()
    assert "dialectic" in plan_v2_skill.lower()
