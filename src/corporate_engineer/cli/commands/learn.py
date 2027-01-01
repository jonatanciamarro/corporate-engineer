"""Learning/quiz CLI command (IMP-0149)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from corporate_engineer.orchestrator.learning_engine import (
    build_learning_report,
    render_learning_report,
)


def register_learn_parser(subparsers: Any) -> argparse.ArgumentParser:
    parser = subparsers.add_parser(
        "learn",
        help="Generate post-task quiz/glossary/common-errors from diff (IMP-0149)",
    )
    parser.add_argument("--task", required=True, help="Task/problem description")
    parser.add_argument("--diff", default="", help="Inline diff/text to analyze")
    parser.add_argument("--diff-file", default=None, help="Path to diff/text file")
    parser.add_argument("--reveal", action="store_true", help="Show answers (gabarito)")
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
    parser.add_argument("--output", "-o", default=None, help="Optional output file")
    return parser


def handle_learn(args: argparse.Namespace) -> int:
    diff_text = getattr(args, "diff", "") or ""
    diff_file = getattr(args, "diff_file", None)
    if diff_file:
        diff_text = Path(diff_file).read_text(encoding="utf-8", errors="replace")
    report = build_learning_report(task=getattr(args, "task", ""), diff_text=diff_text)
    if getattr(args, "format", "markdown") == "json":
        output = json.dumps(json.loads(report.model_dump_json()), indent=2, ensure_ascii=False)
    else:
        output = render_learning_report(report, reveal=bool(getattr(args, "reveal", False)))
    out_file = getattr(args, "output", None)
    if out_file:
        path = Path(out_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(output + "\n", encoding="utf-8")
        print(f"Learning report exported to: {out_file}")
    else:
        print(output)
    return 0


__all__ = ["handle_learn", "register_learn_parser"]
