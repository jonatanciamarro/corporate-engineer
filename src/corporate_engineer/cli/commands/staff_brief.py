"""Staff-brief CLI command: mentor brief + 3-layer guidance (IMP-0045/IMP-0146).

Extracted from cli/commands/orchestrator.py to respect the 800-line CLI
ceiling (ADR-026); re-exported there for the historical import surface.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any


def register_staff_brief_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `staff-brief` command (IMP-0045)."""
    brief_parser = subparsers.add_parser(
        "staff-brief",
        help="Generate adaptive Staff Tech Lead & Mentor brief + interview STAR defense (IMP-0045)",
    )
    brief_parser.add_argument("topic", help="Decision, ticket, or architectural topic to evaluate")
    brief_parser.add_argument(
        "--risk-level",
        choices=["LOW", "MEDIUM", "HIGH", "CRITICAL"],
        default="MEDIUM",
        help="Risk tier controlling adaptive depth (default: MEDIUM)",
    )
    brief_parser.add_argument(
        "--domain",
        default=None,
        help="Optional domain override (mcp, orchestrator, rag, quality, mentor)",
    )
    brief_parser.add_argument(
        "--files",
        nargs="*",
        default=[],
        help="Optional relative file paths for AST/BlastRadius evidence",
    )
    brief_parser.add_argument(
        "--workspace",
        "-w",
        default=".",
        help="Workspace root path (default: .)",
    )
    brief_parser.add_argument(
        "--quiz-answer",
        default=None,
        help="Optional Active Recall answer to calibrate against Senior/Staff bar",
    )
    # IMP-0146: canonical 3-layer template (Simples/Pratico/Detalhado).
    brief_parser.add_argument(
        "--brief",
        action="store_true",
        help="Render only Simples + Pratico (short mode, IMP-0146)",
    )
    brief_parser.add_argument(
        "--detailed",
        action="store_true",
        help="Render Simples + Pratico + Detalhado + risco/impacto/alternativa/rollback (IMP-0146)",
    )
    brief_parser.add_argument(
        "--context",
        choices=["gate", "review", "error", "general"],
        default="general",
        help="Guidance context for the 3-layer template (default: general)",
    )
    brief_parser.add_argument(
        "--impact", default="", help="Change impact for the risk block (IMP-0146)"
    )
    brief_parser.add_argument(
        "--alternative", default="", help="Alternative considered for the risk block (IMP-0146)"
    )
    brief_parser.add_argument(
        "--rollback", default="", help="Rollback plan for the risk block (IMP-0146)"
    )
    brief_parser.add_argument(
        "--format",
        choices=["text", "json", "markdown"],
        default="markdown",
        help="Output format: text, json, or markdown (default: markdown)",
    )
    brief_parser.add_argument(
        "--output",
        "-o",
        default=None,
        help="Optional file path to export Staff brief",
    )
    return brief_parser


def handle_staff_brief(args: argparse.Namespace) -> int:
    """Handle `staff-brief` CLI subcommand (IMP-0045)."""
    from corporate_engineer.orchestrator.staff_mentor import (
        StaffMentorEngine,
        format_report_payload,
    )

    workspace = Path(args.workspace).resolve()
    engine = StaffMentorEngine(workspace_root=workspace)
    report = engine.build_brief(
        topic=args.topic,
        risk_level=getattr(args, "risk_level", "MEDIUM"),
        domain=getattr(args, "domain", None),
        target_files=list(getattr(args, "files", []) or []),
    )

    quiz_answer = getattr(args, "quiz_answer", None)
    quiz_feedback = None
    if quiz_answer is not None and report.quiz_challenge is not None:
        quiz_feedback = engine.evaluate_quiz_answer(report.quiz_challenge, str(quiz_answer))

    # IMP-0146: opt-in 3-layer template. Default output is unchanged unless a
    # layer flag or change-context field is supplied.
    from corporate_engineer.orchestrator.mentor_layers import (
        build_guidance_from_brief,
        render_mentor_guidance,
    )

    _layers_requested = bool(
        getattr(args, "brief", False)
        or getattr(args, "detailed", False)
        or getattr(args, "impact", "")
        or getattr(args, "alternative", "")
        or getattr(args, "rollback", "")
    )
    _layers_mode = (
        "detailed"
        if getattr(args, "detailed", False)
        else "brief"
        if getattr(args, "brief", False)
        else "standard"
    )
    _guidance_text = ""
    if _layers_requested:
        _guidance = build_guidance_from_brief(
            report,
            context=str(getattr(args, "context", "general") or "general"),
            impact=str(getattr(args, "impact", "") or ""),
            alternative=str(getattr(args, "alternative", "") or ""),
            rollback=str(getattr(args, "rollback", "") or ""),
        )
        _guidance_text = render_mentor_guidance(_guidance, mode=_layers_mode)

    fmt = getattr(args, "format", "markdown")
    if fmt == "json":
        output_text = json.dumps(
            format_report_payload(report, quiz_feedback=quiz_feedback),
            indent=2,
            ensure_ascii=False,
        )
    elif fmt == "markdown":
        if _layers_requested and _layers_mode == "brief":
            output_text = _guidance_text
        else:
            output_text = engine.format_markdown(report)
            if _guidance_text:
                output_text = _guidance_text + "\n" + output_text
        if quiz_feedback is not None:
            output_text += (
                f"\n\n### 📋 Calibragem Banca Staff ({quiz_feedback.score_out_of_10}/10 | "
                f"{'APROVADO' if quiz_feedback.passed_staff_bar else 'REFORÇAR'})\n"
                f"- **Resposta Lapidada**: {quiz_feedback.polished_answer}"
            )
    else:
        lines = [
            f"StaffMentor | Domínio: {report.domain} | Risco: {report.risk_level} | Profundidade: {report.depth.value}",
            f"Evidências: {report.evidence_summary}",
            f"Dica Principal: {report.production_tips[0].title} — {report.production_tips[0].production_trick}",
        ]
        if quiz_feedback is not None:
            lines.append(
                f"Quiz Staff: {quiz_feedback.score_out_of_10}/10 (passed={quiz_feedback.passed_staff_bar})"
            )
        output_text = "\n".join(lines)

    out_file = getattr(args, "output", None)
    if out_file:
        out_p = Path(out_file)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(output_text, encoding="utf-8")
        print(f"Staff brief exportado para: {out_file}")
    else:
        print(output_text)

    return 0


__all__ = ["handle_staff_brief", "register_staff_brief_parser"]
