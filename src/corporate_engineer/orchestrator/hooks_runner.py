"""
Hooks Runner & Pipeline Injection Bridge (IMP-0025).
Connects Antigravity lifecycle events (SessionStart, PreInvocation, Stop)
to the Corp-Pipeline Master Orchestrator, Proactive Anticipator, and Quality Gates.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from corporate_engineer import git_utils
from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator
from corporate_engineer.prompt.refiner import ContextAwarePromptRefiner
from corporate_engineer.telemetry.fallback import emit_fallback_event
from corporate_engineer.telemetry.tracer import AgentTracer

_MAX_TURN1_HOOK_CHARS = 300

# IMP-0052 / ADR-044: every live hook dispatch emits a traceable span (RLock-protected).
_HOOK_TRACER = AgentTracer(service_name="corp-pipeline-hooks")


def _parse_invocation_num(payload: dict[str, Any]) -> int:
    raw = payload.get("invocationNum", 1)
    if isinstance(raw, bool):
        return 1
    try:
        return int(raw)
    except (TypeError, ValueError):
        return 1


def _truncate_hook_message(message: str, limit: int = _MAX_TURN1_HOOK_CHARS) -> str:
    if len(message) <= limit:
        return message
    return message[: limit - 3].rstrip() + "..."


def _pipeline_preview(prompt: str, root: Path, risk_level: str) -> str:
    """Run phases 0->1.7 + Gate 1 advisory in memory (read-only, no checkpoints)."""
    try:
        from corporate_engineer.models import TaskInput
        from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph

        graph = AutonomousEngineeringGraph(
            task=TaskInput(
                ticket_id="PREVIEW",
                description=prompt,
                workspace_path=str(root),
            )
        )
        graph.step_plan(prompt, include_adversarial=True)
        graph.step_red_team()
        graph.step_transcend()
        state = graph.step_reverify()
        verdict = state.adversarial_verdict
        status = verdict.status.value if verdict is not None else "UNKNOWN"
        advisory = graph.step_gate_1(topic=prompt, risk_level=risk_level)
        return f"PIPE:0->1.7->G1 {status}/{advisory.recommended_action.value}"
    except Exception:  # noqa: BLE001
        return ""


def generate_pre_invocation_hook_output(
    payload: dict[str, Any],
    workspace_root: Path | str | None = None,
) -> dict[str, Any]:
    """
    Gera a carga útil de injeção protojson para o evento PreInvocation do Antigravity.
    No turno 1 injeta resumo compacto (<=300 chars); nos turnos seguintes retorna {}.
    """
    if _parse_invocation_num(payload) > 1:
        return {}

    root = Path(workspace_root).resolve() if workspace_root else Path.cwd().resolve()
    last_user_input = str(payload.get("lastUserInput", "")).strip()

    branch_suffix = ""
    try:
        branch = git_utils.get_current_branch(root)
        if branch.startswith(("feat/", "fix/", "chore/", "refactor/")):
            branch_suffix = f" [{branch}]"
    except Exception:  # noqa: BLE001, S110
        pass

    header = f"[CORP-PIPELINE / PROACTIVE INTELLIGENCE]{branch_suffix}"
    if last_user_input:
        try:
            with _HOOK_TRACER.span(
                "hooks_runner.pre_invocation",
                attributes={"workspace": str(root), "turn": _parse_invocation_num(payload)},
            ):
                anticipator = ProactiveAnticipator(workspace_path=root)
                plan = anticipator.anticipate(last_user_input)
            agents = ",".join(plan.recommended_agents[:2]) or "architect"
            action = " ".join(plan.step_immediate_1.action.split())
            rt_part = ""
            if plan.adversarial_verdict and not plan.adversarial_verdict.bypassed:
                rt_part = (
                    f" {plan.dialectical_summary.split(' [', 1)[0]}"
                    if plan.dialectical_summary
                    else f" RT:{plan.adversarial_verdict.status.value}"
                )
            mentor_part = f" {plan.staff_brief_summary}" if plan.staff_brief_summary else ""
            adv_part = (
                f" {plan.frontier_advisory_summary}" if plan.frontier_advisory_summary else ""
            )
            ref_part = ""
            try:
                spec = ContextAwarePromptRefiner(workspace_path=root).refine(last_user_input)
            except Exception:  # noqa: BLE001
                spec = None
            if spec is not None and not spec.is_bypassed:
                ref_part = f" REF:{spec.target_domain}[{len(spec.affected_modules)}mod]"
            risk_level = getattr(plan.risk_level, "value", plan.risk_level)
            preview = _pipeline_preview(last_user_input, root, str(risk_level))
            pipe_part = f" {preview}" if preview else ""
            doc_part = (
                f" {plan.doctor_summary}"
                if plan.doctor_summary and plan.doctor_summary != "ENV:OK"
                else ""
            )
            fb_part = f" [FALLBACK:{len(plan.fallback_warnings)}]" if plan.fallback_warnings else ""
            summary = (
                f"{header} {plan.target_domain.upper()}({plan.risk_level})"
                f"[{agents}]{rt_part}{mentor_part}{adv_part}{ref_part}{pipe_part}{doc_part}{fb_part}: {action}"
            )
        except Exception as exc:  # noqa: BLE001
            emit_fallback_event(
                component="orchestrator.hooks_runner",
                primary="ProactiveAnticipator",
                fallback="minimal-hook-summary",
                reason=str(exc),
                action_required="Inspect ProactiveAnticipator initialization and dependencies",
            )
            summary = f"{header} Active (fallback: {exc})"
    else:
        summary = f"{header} Ready."

    compact_message = _truncate_hook_message(summary)
    return {"injectSteps": [{"systemMessage": {"systemMessage": compact_message}}]}
