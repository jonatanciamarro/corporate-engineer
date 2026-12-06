"""
Frontier Staff Advisor CLI Commands (`gate-advise`, interactive gate handler) (IMP-0059 / ADR-049).
Extracted into a dedicated modular command file per ADR-026 (< 800 lines ceiling).
"""

from __future__ import annotations

import argparse
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

from corporate_engineer.models import (
    GateAdvisoryReport,
    GateHumanDecision,
    HumanGateAction,
)
from corporate_engineer.orchestrator.frontier_advisor import (
    FrontierStaffAdvisorEngine,
    format_advisor_payload,
)


def register_gate_advise_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `gate-advise` command (IMP-0059)."""
    adv_parser = subparsers.add_parser(
        "gate-advise",
        help="Run Frontier Staff Advisor (`o-que-voce-faria`) for Gate 1 or Gate 2 (IMP-0059)",
    )
    adv_parser.add_argument("topic", help="Decision, plan, or ticket topic to evaluate")
    adv_parser.add_argument(
        "--gate",
        choices=["GATE_1", "GATE_2"],
        default="GATE_1",
        help="Pipeline gate phase (default: GATE_1)",
    )
    adv_parser.add_argument(
        "--ticket",
        default="CLI-GATE",
        help="Ticket identifier (default: CLI-GATE)",
    )
    adv_parser.add_argument(
        "--risk-level",
        choices=["LOW", "MEDIUM", "HIGH", "CRITICAL"],
        default="MEDIUM",
        help="Target risk tier (default: MEDIUM)",
    )
    adv_parser.add_argument(
        "--audit-passed",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="For GATE_2: whether Pre-Flight checks passed (default: True)",
    )
    adv_parser.add_argument(
        "--files",
        nargs="*",
        default=[],
        help="Optional relative file paths for AST/BlastRadius evidence",
    )
    adv_parser.add_argument(
        "--workspace",
        "-w",
        default=".",
        help="Workspace root path (default: .)",
    )
    adv_parser.add_argument(
        "--format",
        choices=["text", "json", "markdown"],
        default="markdown",
        help="Output format: text, json, or markdown (default: markdown)",
    )
    adv_parser.add_argument(
        "--output",
        "-o",
        default=None,
        help="Optional file path to export advisory",
    )
    return adv_parser


def build_interactive_cli_gate_handler() -> Callable[[GateAdvisoryReport], GateHumanDecision]:
    """Build an interactive stdin gate handler presenting the Frontier Staff Advisor brief."""

    def _cli_gate_handler(advisory: GateAdvisoryReport) -> GateHumanDecision:
        print(FrontierStaffAdvisorEngine.format_markdown(advisory))
        raw = input("Decisão [sim/proceed | nao/deny | outro prompt]: ").strip()
        low = raw.lower()
        if low in ("", "sim", "s", "yes", "y", "proceed", "confirm"):
            return GateHumanDecision(
                gate_phase=advisory.gate_phase,
                action=HumanGateAction.CONFIRM,
                rationale="Confirmed via CLI",
            )
        if low in ("nao", "não", "n", "no", "deny", "abort"):
            return GateHumanDecision(
                gate_phase=advisory.gate_phase,
                action=HumanGateAction.DENY,
                rationale="Denied via CLI",
            )
        return GateHumanDecision(
            gate_phase=advisory.gate_phase,
            action=HumanGateAction.REPROMPT,
            new_prompt=raw,
            rationale="Reprompted via CLI",
        )

    return _cli_gate_handler


def handle_gate_advise(args: argparse.Namespace) -> int:
    """Handle `gate-advise` CLI subcommand (IMP-0059)."""
    workspace = Path(args.workspace).resolve()
    engine = FrontierStaffAdvisorEngine(workspace_root=workspace)
    gate = getattr(args, "gate", "GATE_1")
    files = list(getattr(args, "files", []) or [])
    risk_level = getattr(args, "risk_level", "MEDIUM")
    ticket = getattr(args, "ticket", "CLI-GATE")

    if gate == "GATE_2":
        report = engine.advise_gate_2(
            ticket_id=ticket,
            topic=args.topic,
            audit_passed=bool(getattr(args, "audit_passed", True)),
            risk_level=risk_level,
            target_files=files,
        )
    else:
        report = engine.advise_gate_1(
            ticket_id=ticket,
            topic=args.topic,
            risk_level=risk_level,
            target_files=files,
        )

    fmt = getattr(args, "format", "markdown")
    if fmt == "json":
        output_text = json.dumps(format_advisor_payload(report), indent=2, ensure_ascii=False)
    elif fmt == "markdown":
        output_text = engine.format_markdown(report)
    else:
        output_text = (
            f"FrontierAdvisor | Gate: {report.gate_phase.value} | "
            f"Degrau: {report.agency_degree} | Rec: {report.recommended_action.value} | "
            f"{report.decision_t0}"
        )

    out_file = getattr(args, "output", None)
    if out_file:
        out_p = Path(out_file)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(output_text, encoding="utf-8")
        print(f"Frontier advisory exportado para: {out_file}")
    else:
        print(output_text)

    return 0
