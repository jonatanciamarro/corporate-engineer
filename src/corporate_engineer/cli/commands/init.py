"""Init/bootstrap command (IMP-0142)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from corporate_engineer.quality.init_bootstrap import bootstrap_repo


def register_init_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `init` command."""
    parser = subparsers.add_parser(
        "init",
        help="Bootstrap corporate-engineer governance in a target repo (IMP-0142)",
    )
    parser.add_argument("--workspace", "-w", default=".", help="Target workspace path (default: .)")
    parser.add_argument(
        "--mode",
        choices=["advisory", "guarded", "strict"],
        default="advisory",
        help="Enforcement mode (default: advisory)",
    )
    parser.add_argument("--dry-run", action="store_true", help="Show actions without writing files")
    parser.add_argument(
        "--no-install-hooks",
        action="store_true",
        help="Do not install git hooks",
    )
    parser.add_argument(
        "--format",
        choices=["text", "json", "markdown"],
        default="markdown",
        help="Output format (default: markdown)",
    )
    parser.add_argument("--output", "-o", default=None, help="Optional file path to write report")
    return parser


def _render_text(report: Any) -> str:
    lines = [
        f"corp init ({'dry-run' if report.dry_run else 'apply'})",
        f"workspace: {report.workspace}",
        f"mode: {report.mode}",
        f"stack: {report.stack}",
        "",
        "Planned actions:",
    ]
    for a in report.planned_actions:
        lines.append(f"- {a.action}: {a.path} ({a.detail})")
    if report.actions_taken:
        lines.append("")
        lines.append("Actions taken:")
        for a in report.actions_taken:
            lines.append(f"- {a}")
    if report.warnings:
        lines.append("")
        lines.append("Warnings:")
        for w in report.warnings:
            lines.append(f"- {w}")
    return "\n".join(lines)


def _render_markdown(report: Any) -> str:
    lines = [
        "# corp init",
        "",
        f"- Workspace: `{report.workspace}`",
        f"- Mode: `{report.mode}`",
        f"- Stack: `{report.stack}`",
        f"- Dry-run: `{report.dry_run}`",
        "",
        "## Planned actions",
    ]
    for a in report.planned_actions:
        lines.append(f"- **{a.action}** `{a.path}` — {a.detail}")
    lines.append("")
    lines.append("## Actions taken")
    if report.actions_taken:
        for a in report.actions_taken:
            lines.append(f"- {a}")
    else:
        lines.append("- (none)")
    if report.warnings:
        lines.append("")
        lines.append("## Warnings")
        for w in report.warnings:
            lines.append(f"- {w}")
    lines.append("")
    lines.append("## Safety")
    lines.append("- No source code was modified.")
    lines.append("- Default mode is advisory (non-intrusive).")
    return "\n".join(lines)


def handle_init(args: argparse.Namespace) -> int:
    """Execute init/bootstrap command."""
    workspace = Path(args.workspace)
    report = bootstrap_repo(
        workspace=workspace,
        mode=args.mode,
        dry_run=args.dry_run,
        install_hooks=not args.no_install_hooks,
    )

    if args.format == "json":
        output = json.dumps(json.loads(report.model_dump_json()), indent=2, ensure_ascii=False)
    elif args.format == "text":
        output = _render_text(report)
    else:
        output = _render_markdown(report)

    if args.output:
        Path(args.output).write_text(output, encoding="utf-8")
        print(f"Report written to: {args.output}")
    else:
        print(output)
    return 0


__all__ = ["handle_init", "register_init_parser"]
