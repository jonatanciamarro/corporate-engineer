"""
Holdout Evaluation CLI command (IMP-0054 / ADR-046).
Runs the reproducible System-One evaluation harness over a frozen JSONL split.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from typing import Any


def register_eval_holdout_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `eval-holdout` command (IMP-0054 / ADR-046)."""
    eval_holdout_parser = subparsers.add_parser(
        "eval-holdout",
        help="Reproducible holdout evaluation: accuracy, majority baseline and ECE calibration (IMP-0054)",
    )
    eval_holdout_parser.add_argument(
        "--split",
        default="data/repo_splits/test.jsonl",
        help="Frozen JSONL split path (default: data/repo_splits/test.jsonl)",
    )
    eval_holdout_parser.add_argument(
        "--workspace",
        default=".",
        help="Workspace root used to locate local ONNX weights (default: cwd)",
    )
    eval_holdout_parser.add_argument(
        "--engines",
        default=None,
        help=(
            "Comma-separated engine filter (heuristic,onnx,majority). "
            "Default: run every available engine; majority baseline is always included."
        ),
    )
    eval_holdout_parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)",
    )
    eval_holdout_parser.add_argument(
        "--dump-pairs",
        default=None,
        help=(
            "Prefix for per-engine (prob, label) JSONL files consumed by "
            "`dataset calibration` (IMP-0111)"
        ),
    )
    return eval_holdout_parser


def _dump_pairs_if_requested(
    prefix: str | None, pairs: dict[str, list[tuple[float, bool]]] | None
) -> None:
    """Write per-engine calibration pairs when --dump-pairs was requested (IMP-0111)."""
    if not prefix or pairs is None:
        return
    from corporate_engineer.eval.holdout import dump_calibration_pairs

    for written in dump_calibration_pairs(pairs, prefix):
        print(f"[EVAL] Pares de calibração em {written}", file=sys.stderr)


def handle_eval_holdout(args: argparse.Namespace) -> int:
    """Run the default evaluation battery, persist the report and print the summary."""
    from corporate_engineer.eval.holdout import persist_eval_report, run_default_evaluation

    workspace = Path(args.workspace).resolve()
    raw_engines = getattr(args, "engines", None)
    engine_filter = (
        [name for name in raw_engines.split(",") if name.strip()] if raw_engines else None
    )
    dump_prefix = getattr(args, "dump_pairs", None)
    pairs_sink: dict[str, list[tuple[float, bool]]] | None = {} if dump_prefix else None
    report = run_default_evaluation(
        split_path=Path(args.split),
        workspace_root=workspace,
        engines=engine_filter,
        pairs_sink=pairs_sink,
    )

    _dump_pairs_if_requested(dump_prefix, pairs_sink)

    persisted: Path | None = None
    try:
        persisted = persist_eval_report(report, workspace_root=workspace)
    except OSError as exc:
        print(f"[EVAL] Falha ao persistir relatório em data/evals: {exc}", file=sys.stderr)

    if args.format == "json":
        print(report.model_dump_json(indent=2))
        if persisted is not None:
            print(f"[EVAL] Relatório persistido em {persisted}", file=sys.stderr)
        return 0

    lines = [
        f"\n{'=' * 64}",
        "📊 SYSTEM-ONE HOLDOUT EVALUATION (IMP-0054 / ADR-046)",
        f"{'=' * 64}",
        f"📦 Split             : {report.split_path}",
        f"🔒 SHA-256           : {report.split_sha256[:16]}...",
        f"🧮 Casos             : {report.total_cases}",
    ]
    for name, stats in sorted(report.engines.items()):
        ci = (
            f" ci95=[{stats.accuracy_ci_low:.0%}, {stats.accuracy_ci_high:.0%}]"
            if stats.accuracy_ci_low is not None and stats.accuracy_ci_high is not None
            else ""
        )
        lines.append(
            f"📈 {name:<20}: accuracy={stats.accuracy:.2%} ece={stats.ece:.3f} "
            f"({stats.correct}/{stats.predicted}){ci}"
        )
    for comparison in report.comparisons:
        verdict = "SIGNIFICANT" if comparison.significant else "not significant"
        lines.append(
            f"⚖️  {comparison.engine} vs {comparison.baseline}: "
            f"b={comparison.engine_only_correct} c={comparison.baseline_only_correct} "
            f"p={comparison.p_value:.4f} {verdict}"
        )
    if report.seal is not None:
        lines.append(
            f"🏷️  Selo {report.seal.target:.0%} ({report.seal.engine}): "
            f"claimed={report.seal.claimed} "
            f"statistically_supported={report.seal.statistically_supported}"
        )
    for name, reason in sorted(report.skipped_engines.items()):
        lines.append(f"⏭️  {name:<20}: SKIPPED — {reason}")
    if persisted is not None:
        lines.append(f"💾 Relatório         : {persisted}")
    lines.append("=" * 64)
    print("\n".join(lines))
    return 0


def register_eval_drift_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `eval-drift` command (IMP-0096)."""
    eval_drift_parser = subparsers.add_parser(
        "eval-drift",
        help="Compare the latest persisted eval report with the ADR-062 baseline (IMP-0096)",
    )
    eval_drift_parser.add_argument(
        "--adr",
        default="docs/adr/ADR-062-statistical-rigor-system-one-holdout.md",
        help="ADR with the documented baseline table (default: ADR-062)",
    )
    eval_drift_parser.add_argument(
        "--reports-dir",
        default="data/evals",
        help="Directory with persisted eval reports (default: data/evals)",
    )
    eval_drift_parser.add_argument(
        "--tolerance",
        type=float,
        default=2.0,
        help="Allowed accuracy drift in percentage points (default: 2.0)",
    )
    return eval_drift_parser


def handle_eval_drift(args: argparse.Namespace) -> int:
    """Compare the newest persisted report with the ADR baseline and print drift."""
    from corporate_engineer.eval.holdout import check_eval_drift

    drift = check_eval_drift(args.adr, reports_dir=args.reports_dir, tolerance_pp=args.tolerance)
    if not drift:
        print("✅ Eval Drift PASS: sem divergência (ou sem relatório/baseline para comparar).")
        return 0
    print("⚠️ Eval Drift detectado:")
    for line in drift:
        print(f" - {line}")
    return 1


__all__ = [
    "handle_eval_drift",
    "handle_eval_holdout",
    "register_eval_drift_parser",
    "register_eval_holdout_parser",
]
