"""Traceability matrix CLI command (IMP-0152)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from corporate_engineer.quality.traceability_matrix import (
    build_traceability_matrix,
    render_traceability_markdown,
)


def register_traceability_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for the ``traceability`` command."""
    parser = subparsers.add_parser(
        "traceability",
        help="Generate the REQ <-> test <-> scenario <-> code <-> PR matrix (IMP-0152)",
    )
    parser.add_argument("--workspace", "-w", default=".", help="Workspace root (default: .)")
    parser.add_argument(
        "--ticket",
        default="",
        help="Optional ticket/IMP filter (e.g. IMP-0152)",
    )
    parser.add_argument(
        "--format",
        choices=["markdown", "json"],
        default="markdown",
        help="Output format (default: markdown)",
    )
    parser.add_argument("--output", "-o", default=None, help="Optional output file path")
    return parser


def handle_traceability(args: argparse.Namespace) -> int:
    """Build and emit the traceability matrix; exit 1 when gaps exist."""
    workspace = Path(args.workspace)
    if not workspace.is_dir():
        print(f"[traceability] workspace nao encontrado: {args.workspace}")
        return 2

    matrix = build_traceability_matrix(workspace, ticket=args.ticket or None)

    if args.format == "json":
        output = json.dumps(json.loads(matrix.model_dump_json()), indent=2, ensure_ascii=False)
    else:
        output = render_traceability_markdown(matrix)

    if args.output:
        out_path = Path(args.output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(output + "\n", encoding="utf-8")
        print(f"Traceability matrix written to: {out_path}")
    else:
        print(output)
    return 0 if matrix.passed else 1


__all__ = ["handle_traceability", "register_traceability_parser"]
