"""
Universal /sysinit Wake-Up CLI Command (IMP-0057 / ADR-050).
Runs real environment, ONNX NLI, MCP stdio handshake, Git/state.md,
fast security/wiring, and multi-harness adapter probes.
"""

from __future__ import annotations

import argparse
from pathlib import Path
from typing import Any

from corporate_engineer.models import SysInitProbeStatus
from corporate_engineer.orchestrator.sysinit import UniversalSysInitEngine


def register_sysinit_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `sysinit` command (IMP-0057)."""
    sys_parser = subparsers.add_parser(
        "sysinit",
        help="Run universal multi-harness /sysinit wake-up probes (IMP-0057)",
    )
    sys_parser.add_argument(
        "--workspace",
        "-w",
        default=".",
        help="Workspace root path (default: .)",
    )
    sys_parser.add_argument(
        "--fix",
        action=argparse.BooleanOptionalAction,
        default=True,
        help="Auto-remediate SAFE_LOCAL gaps via EnvironmentDoctor (default: True)",
    )
    sys_parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Bypass cached EnvironmentDoctor results",
    )
    sys_parser.add_argument(
        "--skip-mcp-probe",
        action="store_true",
        help="Skip live MCP stdio handshake subprocess probe",
    )
    sys_parser.add_argument(
        "--timeout",
        type=float,
        default=15.0,
        help="Timeout in seconds for live MCP stdio handshake probe (default: 15.0)",
    )
    sys_parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero on WARN/DEGRADED as well as FAIL",
    )
    sys_parser.add_argument(
        "--format",
        choices=["text", "json", "markdown"],
        default="text",
        help="Output format: text, json, or markdown (default: text)",
    )
    sys_parser.add_argument(
        "--output",
        "-o",
        default=None,
        help="Optional file path to write wake-up report",
    )
    return sys_parser


def handle_sysinit(args: argparse.Namespace) -> int:
    """Execute universal /sysinit wake-up probes and render report."""
    workspace = Path(args.workspace).resolve()
    timeout = float(getattr(args, "timeout", 15.0) or 15.0)
    engine = UniversalSysInitEngine(workspace_root=workspace, probe_timeout_seconds=timeout)
    report = engine.run(
        fix=bool(getattr(args, "fix", True)),
        use_cache=not bool(getattr(args, "no_cache", False)),
        skip_mcp_probe=bool(getattr(args, "skip_mcp_probe", False)),
    )

    fmt = getattr(args, "format", "text")
    if fmt == "json":
        output_text = report.model_dump_json(indent=2)
    elif fmt == "markdown":
        output_text = UniversalSysInitEngine.format_markdown(report)
    else:
        output_text = UniversalSysInitEngine.format_text(report)

    out_file = getattr(args, "output", None)
    if out_file:
        out_p = Path(out_file).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(output_text, encoding="utf-8")
        if fmt != "json":
            print(f"✅ Relatório /sysinit salvo em: {out_p}")
    else:
        print(output_text)

    has_fail = any(c.status == SysInitProbeStatus.FAIL for c in report.checks)
    if has_fail:
        return 1
    if bool(getattr(args, "strict", False)) and report.overall_status == "DEGRADED":
        return 1
    return 0
