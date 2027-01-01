"""Data governance CLI command: scan/redact text and check actions (IMP-0145)."""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from corporate_engineer.quality.data_governance import (
    classify_text,
    evaluate_safe_action,
    redact_text,
)


def register_data_governance_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for the ``data-governance`` command."""
    parser = subparsers.add_parser(
        "data-governance",
        help="Classify/redact sensitive data and check destructive actions (IMP-0145)",
    )
    parser.add_argument(
        "--action",
        choices=["scan", "redact", "check-action"],
        default="scan",
        help="Action: scan text, redact text, or evaluate a command (default: scan)",
    )
    parser.add_argument("-w", "--workspace", default=".", help="Workspace root (default: .)")
    parser.add_argument("--text", default="", help="Text to scan/redact")
    parser.add_argument("--command", default="", help="Command string to evaluate (check-action)")
    parser.add_argument(
        "--mode",
        choices=["advisory", "confirm", "strict"],
        default=None,
        help="Safe-mode override (defaults to config/env resolution)",
    )
    parser.add_argument(
        "--confirm",
        action="store_true",
        help="Record explicit human confirmation for a destructive action",
    )
    parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text; check-action always emits JSON)",
    )
    parser.add_argument("--output", "-o", default=None, help="Optional output file path")
    return parser


def _emit(payload_text: str, output: str | None) -> None:
    if output:
        out_path = Path(output)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(payload_text + "\n", encoding="utf-8")
        print(f"Report written to: {out_path}")
    else:
        print(payload_text)


def handle_data_governance(args: argparse.Namespace) -> int:
    """Execute scan/redact/check-action and return a process-style exit code."""
    if args.action == "redact":
        if not args.text:
            print("data-governance redact: --text is required")
            return 2
        redacted = redact_text(args.text)
        _emit(redacted, args.output)
        return 0

    if args.action == "check-action":
        if not args.command:
            print("data-governance check-action: --command is required")
            return 2
        decision = evaluate_safe_action(
            args.command,
            mode=args.mode,
            confirmed=args.confirm,
            workspace=Path(args.workspace),
        )
        payload = json.dumps(json.loads(decision.model_dump_json()), indent=2, ensure_ascii=False)
        _emit(payload, args.output)
        return 0 if decision.allowed else 3

    # scan (default)
    if not args.text:
        print("data-governance scan: --text is required")
        return 2
    result = classify_text(args.text)
    if args.format == "json":
        payload = json.dumps(json.loads(result.model_dump_json()), indent=2, ensure_ascii=False)
    else:
        lines = [f"classification: {result.classification}", f"redacted: {result.redacted_text}"]
        if result.findings:
            lines.append("findings:")
            lines.extend(f"- [{f.kind}] {f.rule} ({f.classification})" for f in result.findings)
        payload = "\n".join(lines)
    _emit(payload, args.output)
    return 3 if result.classification == "SECRET" else 0


__all__ = ["handle_data_governance", "register_data_governance_parser"]
