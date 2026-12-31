"""
Control-flow outcome types for ``PipelinePhaseExecutor`` (IMP-0070 / ADR-061).

Extracted from ``graph_phases.py`` so the phase executor module stays within
the structural LOC budget after formatting (IMP-0069 / ADR-061).
"""

from __future__ import annotations

import time
from typing import Any, NamedTuple

from corporate_engineer.models import (
    DialecticalLoopResult,
    RevisedPromptSpec,
    RunExecutionReport,
    RunExecutionStatus,
)

__all__ = [
    "AuditLoopOutcome",
    "GatePhaseOutcome",
    "LoopOutcome",
    "PlanningPhaseOutcome",
    "advance_gate_reprompt",
    "build_initial_run_details",
    "phase_contract_violation_report",
]


class GatePhaseOutcome(NamedTuple):
    """Control-flow result of a human gate phase (IMP-0070).

    ``terminal_report`` ends the pipeline; ``reprompt_prompt`` asks the caller
    to continue the main loop with a (possibly empty) replacement prompt.
    """

    terminal_report: RunExecutionReport | None = None
    reprompt_prompt: str | None = None


class PlanningPhaseOutcome(NamedTuple):
    """Result of the planning + adversarial dialectic phase (IMP-0070)."""

    anticipation_plan: Any
    spec: RevisedPromptSpec
    dialectical_result: DialecticalLoopResult
    terminal_report: RunExecutionReport | None = None


class AuditLoopOutcome(NamedTuple):
    """Result of the implement/audit retry loop (IMP-0070)."""

    terminal_report: RunExecutionReport | None = None
    audit_passed: bool = False
    secret_ok: bool = False
    wiring_ok: bool = False


class LoopOutcome(NamedTuple):
    """Result of the phase orchestration loop (IMP-0070)."""

    current_prompt: str
    terminal_report: RunExecutionReport | None = None


def advance_gate_reprompt(
    new_prompt: str, reprompt_count: int, current_prompt: str
) -> tuple[int, str]:
    """Apply one Gate reprompt: bump the shared counter and swap the prompt when given."""
    stripped = new_prompt.strip()
    return reprompt_count + 1, stripped or current_prompt


def _initial_run_warnings(dry_run: bool, no_executor: bool) -> list[str]:
    """Build the run warnings for simulation modes (dry-run / no executor)."""
    warnings: list[str] = []
    if dry_run:
        warnings.append(
            "Dry-run simulation mode active: source mutations and remote git push are disabled."
        )
    if no_executor:
        warnings.append(
            "No code_executor provided for live run (dry_run=False); "
            "delivery blocked (SIMULATED_NO_EXECUTOR)."
        )
    return warnings


def build_initial_run_details(
    dry_run: bool, no_executor: bool, code_executor: Any
) -> tuple[list[str], dict[str, Any], str, bool]:
    """Build warnings/details/execution_mode for a pipeline run (IMP-0138)."""
    warnings = _initial_run_warnings(dry_run, no_executor)
    execution_mode = (
        "custom-code-executor" if code_executor is not None else "deterministic-pipeline"
    )
    is_simulated = dry_run or no_executor
    details: dict[str, Any] = {"execution_mode": execution_mode, "is_simulated": is_simulated}
    return warnings, details, execution_mode, is_simulated


def phase_contract_violation_report(
    graph: Any,
    current_prompt: str,
    details: dict[str, Any],
    warnings: list[str],
    checkpoints_created: list[str],
    is_simulated: bool,
    t0: float,
) -> RunExecutionReport | None:
    """Audit captured events; return a blocking terminal report on violation (IMP-0138)."""
    events = getattr(graph, "_phase_events", None)
    if events is None:
        return None
    from corporate_engineer.quality.phase_contract import PhaseContractAuditor

    report = PhaseContractAuditor().audit(list(events))
    details["phase_contract"] = report.model_dump()
    if not report.violations:
        return None
    warnings.append("Phase contract violation before Gate 2.")
    return RunExecutionReport(
        ticket_id=graph.task.ticket_id,
        task_description=current_prompt,
        status=RunExecutionStatus.AUDIT_FAILED,
        final_phase="GATE_2",
        iterations=graph.state.iteration_count,
        checkpoints_created=checkpoints_created,
        refined_plan=graph.state.plan,
        test_files=graph.state.test_files,
        code_changes_count=len(graph.state.code_changes),
        audit_passed=False,
        is_simulated=is_simulated,
        warnings=warnings,
        duration_seconds=round(time.perf_counter() - t0, 4),
        details=details,
    )
