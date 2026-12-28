"""Spec scaffold CLI command (IMP-0130)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from corporate_engineer.quality.spec_scaffold import scan_spec_scaffold, write_scaffold_stub


def register_spec_scaffold_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `spec-scaffold` command."""
    parser = subparsers.add_parser(
        "spec-scaffold",
        help="Generate deterministic scaffold report from an SDD spec (IMP-0130)",
    )
    parser.add_argument(
        "--spec",
        required=True,
        help="Path to spec directory (e.g. docs/specs/IMP-0125)",
    )
    parser.add_argument(
        "--workspace",
        default=".",
        help="Workspace root path (default: .)",
    )
    parser.add_argument(
        "--format",
        choices=["text", "json", "markdown"],
        default="text",
        help="Output format (default: text)",
    )
    parser.add_argument(
        "--write",
        action="store_true",
        help="Create missing test stub only (never overwrites)",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Optional file path to write report",
    )
    return parser


def _render_text(report: Any) -> str:
    lines: list[str] = []
    lines.append(f"Spec scaffold: {report.imp_id}")
    lines.append(f"Spec dir: {report.spec_dir}")
    lines.append("")
    lines.append("Requirements:")
    if not report.requirements:
        lines.append("  (none found)")
    for req in report.requirements:
        status = "CITED" if req.has_test_citation else "MISSING_TEST"
        task = "task=yes" if req.task_covered else "task=no"
        lines.append(f"  - {req.req_id}: {status} ({task})")
        for cite in req.citing_tests:
            lines.append(f"      cite: {cite}")
    lines.append("")
    lines.append("6-elo checklist:")
    for elo in report.elo_checklist:
        mark = "PRESENT" if elo.present else "MISSING"
        lines.append(f"  - {elo.elo}: {mark} ({elo.evidence})")
    if report.warnings:
        lines.append("")
        lines.append("Warnings:")
        for warning in report.warnings:
            lines.append(f"  - {warning}")
    lines.append("")
    lines.append(f"Suggested stub: {report.stub_path}")
    return "\n".join(lines)


def _render_markdown(report: Any) -> str:
    lines: list[str] = []
    lines.append(f"# Spec Scaffold ? {report.imp_id}")
    lines.append("")
    lines.append(f"- Spec dir: `{report.spec_dir}`")
    lines.append("")
    lines.append("## Requirements")
    if not report.requirements:
        lines.append("- (none found)")
    for req in report.requirements:
        status = "? CITED" if req.has_test_citation else "? MISSING_TEST"
        task = "task=yes" if req.task_covered else "task=no"
        lines.append(f"- `{req.req_id}`: {status} ({task})")
    lines.append("")
    lines.append("## 6-elo checklist")
    for elo in report.elo_checklist:
        mark = "PRESENT" if elo.present else "MISSING"
        lines.append(f"- {mark} `{elo.elo}` - {elo.evidence}")
    if report.warnings:
        lines.append("")
        lines.append("## Warnings")
        for warning in report.warnings:
            lines.append(f"- {warning}")
    lines.append("")
    lines.append(f"## Suggested stub\n`{report.stub_path}`")
    return "\n".join(lines)


def handle_spec_scaffold(args: argparse.Namespace) -> int:
    """Execute the spec scaffold command."""
    workspace = Path(args.workspace)
    spec_dir = Path(args.spec)
    if not spec_dir.is_absolute():
        spec_dir = workspace / spec_dir
    report = scan_spec_scaffold(spec_dir, workspace)

    written_path: str | None = None
    if args.write:
        try:
            written_path = str(write_scaffold_stub(report, workspace))
        except FileExistsError as exc:
            print(str(exc))
            return 2

    if args.format == "json":
        payload = json.loads(report.model_dump_json())
        payload["written_stub"] = written_path
        output = json.dumps(payload, indent=2, ensure_ascii=False)
    elif args.format == "markdown":
        output = _render_markdown(report)
        if written_path:
            output += f"\n\nStub written: `{written_path}`"
    else:
        output = _render_text(report)
        if written_path:
            output += f"\nStub written: {written_path}"

    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
        print(f"Report written to: {args.output}")
    else:
        print(output)
    return 0
