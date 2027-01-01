"""PR/Gate report CLI command (IMP-0144)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from corporate_engineer.quality.pr_report import (
    build_report,
    collect_changes,
    load_evidence_json,
    render_markdown,
)


def register_pr_report_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for the ``pr-report`` command."""
    parser = subparsers.add_parser(
        "pr-report",
        help="Generate a deterministic, evidence-based PR/Gate report (IMP-0144)",
    )
    parser.add_argument("--workspace", "-w", default=".", help="Workspace root (default: .)")
    parser.add_argument("--base", default="main", help="Base ref for git diff (default: main)")
    parser.add_argument("--no-git", action="store_true", help="Do not collect git change metadata")
    parser.add_argument("--title", default="Relatorio de PR/Gate", help="Report title")
    parser.add_argument("--ticket", default="", help="Ticket/IMP id (e.g. IMP-0144)")
    parser.add_argument(
        "--risk",
        choices=["LOW", "MEDIUM", "HIGH"],
        default="MEDIUM",
        help="Risk level (default: MEDIUM)",
    )
    parser.add_argument("--tier", default=None, help="Delivery tier (defaults to risk level)")
    parser.add_argument("--summary", default="", help="Human summary of the change")
    parser.add_argument("--impact", default="", help="Impact / blast radius text")
    parser.add_argument("--rollback", default="", help="Rollback plan")
    parser.add_argument("--security", default="", help="Security notes")
    parser.add_argument("--next-step", action="append", default=None, help="Next step (repeatable)")
    parser.add_argument(
        "--alternative", action="append", default=None, help="Alternative considered (repeatable)"
    )
    parser.add_argument(
        "--not-tested", action="append", default=None, help="Explicit untested area (repeatable)"
    )
    parser.add_argument(
        "--evidence-json",
        default=None,
        help="Path to JSON list of evidence items (key/status/command/detail)",
    )
    parser.add_argument(
        "--format",
        choices=["markdown", "json"],
        default="markdown",
        help="Output format (default: markdown)",
    )
    parser.add_argument("--output", "-o", default=None, help="Optional output file path")
    return parser


def handle_pr_report(args: argparse.Namespace) -> int:
    """Build and emit the PR/Gate report."""
    workspace = Path(args.workspace)

    changes = None if args.no_git else collect_changes(workspace, base=args.base)

    evidence: list[dict[str, Any]] = []
    if args.evidence_json:
        try:
            evidence = load_evidence_json(Path(args.evidence_json))
        except (OSError, ValueError, json.JSONDecodeError) as exc:
            print(f"[pr-report] erro ao ler evidence JSON: {exc}")
            return 2

    report = build_report(
        title=args.title,
        ticket=args.ticket,
        summary=args.summary,
        risk_level=args.risk,
        tier=args.tier,
        impact=args.impact,
        alternatives=args.alternative or (),
        rollback=args.rollback,
        next_steps=args.next_step or (),
        not_tested=args.not_tested or (),
        security_notes=args.security,
        changes=changes,
        evidence=evidence,
    )

    if args.format == "json":
        output = json.dumps(json.loads(report.model_dump_json()), indent=2, ensure_ascii=False)
    else:
        output = render_markdown(report)

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output + "\n", encoding="utf-8")
        print(f"Report written to: {out_path}")
    else:
        print(output)
    return 0


__all__ = ["handle_pr_report", "register_pr_report_parser"]
