"""Interview/live-coding coach CLI command (IMP-0147)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from corporate_engineer.orchestrator.interview_coach import (
    build_interview_plan,
    render_interview_plan,
)


def register_interview_coach_parser(subparsers: Any) -> argparse.ArgumentParser:
    parser = subparsers.add_parser(
        "interview-coach",
        help="Generate a live-coding/interview reasoning plan with hints and rubric (IMP-0147)",
    )
    parser.add_argument("--problem", required=True, help="Problem statement or coding task")
    parser.add_argument(
        "--level", choices=["junior", "senior"], default="junior", help="Candidate level"
    )
    parser.add_argument(
        "--language", default="python", help="Implementation language (default: python)"
    )
    parser.add_argument("--format", choices=["markdown", "json"], default="markdown")
    parser.add_argument("--detailed", action="store_true", help="Include extra senior notes")
    parser.add_argument("--output", "-o", default=None, help="Optional output file")
    return parser


def handle_interview_coach(args: argparse.Namespace) -> int:
    plan = build_interview_plan(
        problem=getattr(args, "problem", ""),
        level=getattr(args, "level", "junior"),
        language=getattr(args, "language", "python"),
    )
    mode = "detailed" if getattr(args, "detailed", False) else "standard"
    if getattr(args, "format", "markdown") == "json":
        output = json.dumps(json.loads(plan.model_dump_json()), indent=2, ensure_ascii=False)
    else:
        output = render_interview_plan(plan, mode=mode)
    out_file = getattr(args, "output", None)
    if out_file:
        path = Path(out_file)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(output + "\n", encoding="utf-8")
        print(f"Interview plan exported to: {out_file}")
    else:
        print(output)
    return 0


__all__ = ["handle_interview_coach", "register_interview_coach_parser"]
