"""
CLI Main Entry Point and Command Dispatcher.
Executes CLI commands by routing parsed arguments to modular domain handlers.
"""

from __future__ import annotations

import sys

from corporate_engineer.cli.commands.advisor import handle_gate_advise
from corporate_engineer.cli.commands.data_governance import handle_data_governance
from corporate_engineer.cli.commands.evaluation import handle_eval_drift, handle_eval_holdout
from corporate_engineer.cli.commands.gate_explain import handle_gate_explain
from corporate_engineer.cli.commands.init import handle_init
from corporate_engineer.cli.commands.interview_coach import handle_interview_coach
from corporate_engineer.cli.commands.learn import handle_learn
from corporate_engineer.cli.commands.lora import handle_lora
from corporate_engineer.cli.commands.mcp import handle_mcp
from corporate_engineer.cli.commands.orchestrator import (
    handle_anticipate,
    handle_dag,
    handle_dialectic,
    handle_run,
    handle_swarm,
)
from corporate_engineer.cli.commands.pr import handle_pr_link
from corporate_engineer.cli.commands.pr_report import handle_pr_report
from corporate_engineer.cli.commands.prompt import handle_prompt
from corporate_engineer.cli.commands.quality import (
    handle_audit,
    handle_clean,
    handle_doctor,
    handle_fix,
    handle_test_surgical,
)
from corporate_engineer.cli.commands.rag import (
    handle_blast_radius,
    handle_eval,
    handle_index,
)
from corporate_engineer.cli.commands.reasoning_report import handle_reasoning_report
from corporate_engineer.cli.commands.spec_scaffold import handle_spec_scaffold
from corporate_engineer.cli.commands.staff_brief import handle_staff_brief
from corporate_engineer.cli.commands.sysinit import handle_sysinit
from corporate_engineer.cli.commands.system_one import (
    handle_benchmark,
    handle_dataset,
    handle_decide,
)
from corporate_engineer.cli.commands.telemetry import handle_telemetry
from corporate_engineer.cli.commands.traceability import handle_traceability
from corporate_engineer.cli.parser import build_parser

_DISPATCH_MAP = {
    "run": handle_run,
    "index": handle_index,
    "audit": handle_audit,
    "dag": handle_dag,
    "mcp": handle_mcp,
    "pr-link": handle_pr_link,
    "eval": handle_eval,
    "blast-radius": handle_blast_radius,
    "telemetry": handle_telemetry,
    "test-surgical": handle_test_surgical,
    "decide": handle_decide,
    "dataset": handle_dataset,
    "fix": handle_fix,
    "clean": handle_clean,
    "doctor": handle_doctor,
    "gate-explain": handle_gate_explain,
    "benchmark": handle_benchmark,
    "swarm": handle_swarm,
    "prompt": handle_prompt,
    "lora": handle_lora,
    "anticipate": handle_anticipate,
    "dialectic": handle_dialectic,
    "staff-brief": handle_staff_brief,
    "gate-advise": handle_gate_advise,
    "eval-holdout": handle_eval_holdout,
    "eval-drift": handle_eval_drift,
    "sysinit": handle_sysinit,
    "spec-scaffold": handle_spec_scaffold,
    "init": handle_init,
    "pr-report": handle_pr_report,
    "reasoning-report": handle_reasoning_report,
    "data-governance": handle_data_governance,
    "interview-coach": handle_interview_coach,
    "learn": handle_learn,
    "traceability": handle_traceability,
}


def _configure_utf8_streams() -> None:
    """Force UTF-8 output so legacy Windows consoles never crash on emoji/box glyphs.

    ``sys.stdout``/``sys.stderr`` may be bound to a legacy code page (for example
    ``cp1252``) that cannot encode characters used across CLI reports, which
    raises ``UnicodeEncodeError`` mid-print. Reconfigure them to UTF-8 with
    ``errors="replace"`` when supported, leaving already-UTF-8 or non-reconfigurable
    streams (``StringIO``, pytest captures) untouched.
    """
    for stream_name in ("stdout", "stderr"):
        stream = getattr(sys, stream_name, None)
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        encoding = (getattr(stream, "encoding", None) or "").lower().replace("-", "")
        if encoding == "utf8":
            continue
        try:
            reconfigure(encoding="utf-8", errors="replace")
        except (OSError, ValueError):
            continue


def main(argv: list[str] | None = None) -> int:
    """Main CLI entry point for corporate-engineer."""
    _configure_utf8_streams()
    parser = build_parser()
    args = parser.parse_args(argv)

    handler = _DISPATCH_MAP.get(args.command)
    if handler is not None:
        return handler(args)

    parser.print_help()
    return 0


if __name__ == "__main__":
    sys.exit(main())
