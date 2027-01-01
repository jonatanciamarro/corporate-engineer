"""Gate explain CLI command (IMP-0150)."""

from __future__ import annotations

import argparse
from typing import Any

from corporate_engineer.quality.gate_explainer import explain_gate_failure, format_gate_explanation


def register_gate_explain_parser(subparsers: Any) -> argparse.ArgumentParser:
    parser = subparsers.add_parser(
        "gate-explain",
        help="Explain a gate BLOCK with reason/risk/unblock steps (IMP-0150)",
    )
    parser.add_argument(
        "--kind", choices=["lint", "tests", "secret", "wiring", "contract"], required=True
    )
    parser.add_argument("--evidence", default="", help="Evidence text")
    parser.add_argument("--detail", default="", help="Failure detail")
    return parser


def handle_gate_explain(args: argparse.Namespace) -> int:
    ex = explain_gate_failure(
        getattr(args, "kind", "contract"),
        evidence=getattr(args, "evidence", ""),
        detail=getattr(args, "detail", ""),
    )
    print(format_gate_explanation(ex))
    return 0


__all__ = ["handle_gate_explain", "register_gate_explain_parser"]
