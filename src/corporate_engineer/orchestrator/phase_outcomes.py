"""
Control-flow outcome types for ``PipelinePhaseExecutor`` (IMP-0070 / ADR-061).

Extracted from ``graph_phases.py`` so the phase executor module stays within
the structural LOC budget after formatting (IMP-0069 / ADR-061).
"""

from __future__ import annotations

from typing import Any, NamedTuple

from corporate_engineer.models import (
    DialecticalLoopResult,
    RevisedPromptSpec,
    RunExecutionReport,
)

__all__ = [
    "AuditLoopOutcome",
    "GatePhaseOutcome",
    "LoopOutcome",
    "PlanningPhaseOutcome",
    "advance_gate_reprompt",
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
