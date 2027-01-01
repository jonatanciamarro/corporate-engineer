"""Reasoning report CLI command (IMP-0148)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from corporate_engineer.quality.reasoning_report import (
    build_reasoning_report,
    render_reasoning_markdown,
)


def register_reasoning_report_parser(subparsers: Any) -> argparse.ArgumentParser:
    parser = subparsers.add_parser(
        "reasoning-report",
        help="Generate a per-task reasoning artifact/template (IMP-0148)",
    )
    parser.add_argument("--ticket", required=True, help="Ticket/IMP id")
    parser.add_argument("--problem", required=True, help="Problem statement")
    parser.add_argument("--context", default="", help="Hypotheses/context")
    parser.add_argument(
        "--option", action="append", default=[], help="Option considered (repeatable)"
    )
    parser.add_argument("--decision", default="", help="Decision")
    parser.add_argument("--tradeoff", action="append", default=[], help="Trade-off (repeatable)")
    parser.add_argument("--test", action="append", default=[], help="Test/evidence (repeatable)")
    parser.add_argument("--risk", default="MEDIUM", help="Risk level")
    parser.add_argument("--rollback", default="", help="Rollback plan")
    parser.add_argument("--adr", default="N/A", help="ADR reference")
    parser.add_argument("--pr", default="N/A", help="PR reference")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
    parser.add_argument("--output", "-o", default=None, help="Optional output file")
    return parser


def handle_reasoning_report(args: argparse.Namespace) -> int:
    report = build_reasoning_report(
        ticket=getattr(args, "ticket", ""),
        problem=getattr(args, "problem", ""),
        context=getattr(args, "context", ""),
        options=getattr(args, "option", []),
        decision=getattr(args, "decision", ""),
        tradeoffs=getattr(args, "tradeoff", []),
        tests=getattr(args, "test", []),
        risk=getattr(args, "risk", "MEDIUM"),
        rollback=getattr(args, "rollback", ""),
        adr=getattr(args, "adr", "N/A"),
        pr=getattr(args, "pr", "N/A"),
    )
    if getattr(args, "format", "markdown") == "json":
        output = json.dumps(json.loads(report.model_dump_json()), indent=2, ensure_ascii=False)
    else:
        output = render_reasoning_markdown(report)
    out_file = getattr(args, "output", None)
    if out_file:
        path = Path(out_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(output + "\n", encoding="utf-8")
        print(f"Reasoning report exported to: {out_file}")
    else:
        print(output)
    return 0


__all__ = ["handle_reasoning_report", "register_reasoning_report_parser"]
