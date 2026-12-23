"""
System-One Probabilistic Routing, Dataset & Benchmark CLI Commands (decide, dataset, benchmark).
Modular domain command package decomposed according to ADR-026 / IMP-0023.
"""

from __future__ import annotations

import argparse
import os
from pathlib import Path
from typing import Any, Literal


def register_decide_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `decide` command."""
    decide_parser = subparsers.add_parser(
        "decide",
        help="Fast System-One probabilistic decisions, agent routing, and triage",
    )
    decide_parser.add_argument(
        "prompt",
        nargs="?",
        default="",
        help="Prompt, requirement, or state to evaluate",
    )
    decide_parser.add_argument(
        "--mode",
        choices=[
            "route",
            "risk",
            "triage",
            "commit",
            "skip",
            "failure",
            "tool-safety",
            "red-team-judge",
            "prune-context",
            "skill-route",
        ],
        default="route",
        help="Decision mode (default: route)",
    )
    decide_parser.add_argument(
        "--diff",
        default="",
        help="Optional git diff content or file path for risk analysis",
    )
    decide_parser.add_argument(
        "--engine",
        choices=["heuristic", "outlines", "nli", "onnx", "auto"],
        default="auto",
        help="Decision engine backend (default: auto)",
    )
    decide_parser.add_argument(
        "--allow-causal-lm",
        action="store_true",
        default=False,
        help="Enable CausalLM target-token log-prob scoring when loading CausalLM ONNX weights",
    )
    decide_parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)",
    )
    decide_parser.add_argument("--output", default=None, help="Optional file path to write output")
    return decide_parser


def register_dataset_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `dataset` command."""
    dataset_parser = subparsers.add_parser(
        "dataset",
        help="Synthetic dataset generation and Colab recipe for System-One SLM fine-tuning (IMP-0014)",
    )
    dataset_parser.add_argument(
        "action",
        choices=["generate", "extract-repo", "recipe", "active-learning", "calibration"],
        default="generate",
        nargs="?",
        help="Action: generate synthetic dataset, extract-repo real dataset, generate Colab recipe, summarize active learning, or fit NLI calibration (default: generate)",
    )
    dataset_parser.add_argument(
        "--input",
        default=None,
        help="Input JSONL of (prob, label) pairs for the calibration action",
    )
    dataset_parser.add_argument(
        "--output",
        "-o",
        default=None,
        help="Target output file/directory path (default depends on action)",
    )
    dataset_parser.add_argument(
        "--samples",
        type=int,
        default=10,
        help="Samples per category for synthetic generation (default: 10)",
    )
    dataset_parser.add_argument(
        "--max-commits",
        type=int,
        default=200,
        help="Maximum git commits to scan during extract-repo (default: 200)",
    )
    dataset_parser.add_argument(
        "--since",
        default=None,
        help="Only scan commits after this git date (e.g. 2026-12-13) during extract-repo",
    )
    dataset_parser.add_argument(
        "--no-merges",
        action="store_true",
        help="Skip merge commits during extract-repo",
    )
    dataset_parser.add_argument(
        "--model",
        default=None,
        help="Target SLM base model for Colab training recipe (default depends on --training-mode)",
    )
    dataset_parser.add_argument(
        "--training-mode",
        choices=["auto", "nli", "causal_lm"],
        default="auto",
        help="Colab recipe mode: auto, nli (SequenceClassification), or causal_lm (default: auto)",
    )
    dataset_parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)",
    )
    return dataset_parser


def register_benchmark_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `benchmark` command."""
    bench_parser = subparsers.add_parser(
        "benchmark",
        help="Autonomous Benchmark & Eval Harness for System-One decision engines (IMP-0015)",
    )
    bench_parser.add_argument(
        "--dataset",
        default="data/system_one_dataset.jsonl",
        help="Path to JSONL dataset (default: data/system_one_dataset.jsonl)",
    )
    bench_parser.add_argument(
        "--engines",
        nargs="+",
        default=["heuristic", "onnx"],
        help="Engines to benchmark: heuristic, onnx, outlines (default: heuristic onnx)",
    )
    bench_parser.add_argument(
        "--iterations",
        type=int,
        default=1,
        help="Number of iterations over the dataset (default: 1)",
    )
    bench_parser.add_argument(
        "--max-samples",
        type=int,
        default=None,
        help="Limit number of dataset samples to evaluate (default: all)",
    )
    bench_parser.add_argument(
        "--warmup",
        type=int,
        default=1,
        help="Warmup iterations before recording latencies (default: 1)",
    )
    bench_parser.add_argument(
        "--format",
        choices=["text", "json", "markdown"],
        default="text",
        help="Output format: text, json, or markdown (default: text)",
    )
    bench_parser.add_argument(
        "--output",
        default=None,
        help="Optional file path to export benchmark report",
    )
    return bench_parser


def handle_decide(args: argparse.Namespace) -> int:
    from corporate_engineer.system_one.base import SystemOneEngine
    from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine
    from corporate_engineer.system_one.nli_engine import ONNXNLIDecisionEngine
    from corporate_engineer.system_one.outlines_engine import OutlinesDecisionEngine
    from corporate_engineer.system_one.router import SystemOneRouter

    engine: SystemOneEngine
    if args.engine == "outlines":
        engine = OutlinesDecisionEngine(fallback_to_heuristic=True)
    elif args.engine in ("nli", "onnx", "auto"):
        engine = ONNXNLIDecisionEngine(
            fallback_to_heuristic=True,
            allow_causal_lm_scoring=bool(getattr(args, "allow_causal_lm", False)),
        )
    else:
        engine = HeuristicDecisionEngine()

    router = SystemOneRouter(engine=engine)
    prompt = args.prompt or ""

    diff_content = args.diff or ""
    if diff_content and os.path.exists(diff_content) and os.path.isfile(diff_content):
        try:
            diff_content = Path(diff_content).read_text(encoding="utf-8", errors="ignore")
        except OSError:
            pass

    if args.mode == "route":
        decision = router.route_agent(prompt)
        if args.format == "json":
            output_str = decision.model_dump_json(indent=2)
        else:
            fb_line = (
                f"⚠️  Fallback      : {decision.fallback_reason}\n"
                if decision.fallback_reason
                else ""
            )
            output_str = (
                f"\n{'=' * 60}\n"
                f"⚡ SYSTEM-ONE AGENT ROUTING (IMP-0013)\n"
                f"{'=' * 60}\n"
                f"🎯 Target Agent  : {decision.choice}\n"
                f"📊 Confidence    : {decision.confidence:.2%}\n"
                f"💡 Rationale     : {decision.rationale}\n"
                f"⚙️  Engine        : {decision.engine_name} (requested: {args.engine})\n"
                f"{fb_line}"
            )
            if decision.probabilities:
                output_str += "📈 Distribution  :\n"
                for opt, prob in sorted(
                    decision.probabilities.items(), key=lambda x: x[1], reverse=True
                )[:5]:
                    output_str += f"   • {opt:<22}: {prob:.2%}\n"
            output_str += f"{'=' * 60}\n"

    elif args.mode == "risk":
        noul = router.assess_risk(diff_content or prompt)
        if args.format == "json":
            output_str = noul.model_dump_json(indent=2)
        else:
            risk_label = "🚨 HIGH RISK / CRITICAL" if noul.decision else "✅ LOW / MODERATE"
            output_str = (
                f"\n{'=' * 60}\n"
                f"🛡️  SYSTEM-ONE RISK ASSESSMENT (IMP-0013)\n"
                f"{'=' * 60}\n"
                f"⚖️  High Risk      : {noul.decision} ({risk_label})\n"
                f"📊 Probability    : {noul.probability:.2%}\n"
                f"💡 Rationale      : {noul.rationale}\n"
                f"{'=' * 60}\n"
            )

    elif args.mode == "commit":
        decision = router.classify_commit(diff_content or prompt)
        if args.format == "json":
            output_str = decision.model_dump_json(indent=2)
        else:
            output_str = (
                f"\n{'=' * 60}\n"
                f"🏷️  SYSTEM-ONE COMMIT CLASSIFICATION (IMP-0014)\n"
                f"{'=' * 60}\n"
                f"🎯 Commit Type   : {decision.choice}\n"
                f"📊 Confidence    : {decision.confidence:.2%}\n"
                f"💡 Rationale     : {decision.rationale}\n"
                f"{'=' * 60}\n"
            )

    elif args.mode == "skip":
        node_name = prompt or "security_scan"
        noul = router.should_skip_node(node_name=node_name, context=diff_content or prompt)
        if args.format == "json":
            output_str = noul.model_dump_json(indent=2)
        else:
            status_label = "⏭️  SKIP (DISPENSÁVEL)" if noul.decision else "▶️  EXECUTE (MANDATÓRIO)"
            output_str = (
                f"\n{'=' * 60}\n"
                f"⚡ SYSTEM-ONE DAG NODE SKIP EVALUATION (IMP-0014)\n"
                f"{'=' * 60}\n"
                f"📌 Target Node   : {node_name}\n"
                f"⚖️  Should Skip   : {noul.decision} ({status_label})\n"
                f"📊 Probability   : {noul.probability:.2%}\n"
                f"💡 Rationale     : {noul.rationale}\n"
                f"{'=' * 60}\n"
            )

    elif args.mode == "failure":
        failure_dec = router.triage_failure(
            node_name="cli_node",
            error_message=prompt or diff_content,
            traceback_snippet=diff_content,
        )
        output_str = (
            failure_dec.model_dump_json(indent=2)
            if args.format == "json"
            else (
                f"\n⚖️  Failure Action : {failure_dec.action} "
                f"(agent={failure_dec.target_agent or 'none'}, engine={failure_dec.engine_name})\n"
            )
        )

    elif args.mode == "tool-safety":
        safety_dec = router.classify_tool_safety(
            tool_name="run_command",
            payload_text=diff_content or prompt,
        )
        output_str = (
            safety_dec.model_dump_json(indent=2)
            if args.format == "json"
            else (
                f"\n🛡️  Tool Unsafe    : {safety_dec.decision} "
                f"({safety_dec.probability:.2%}, engine={safety_dec.engine_name})\n"
            )
        )

    elif args.mode == "red-team-judge":
        judge_dec = router.judge_red_team_finding(
            plan_text=diff_content or prompt,
            category="GENERAL",
            title=prompt[:80] or "Red Team Finding",
        )
        output_str = (
            judge_dec.model_dump_json(indent=2)
            if args.format == "json"
            else (
                f"\n⚔️  Unmitigated    : {judge_dec.decision} "
                f"({judge_dec.probability:.2%}, engine={judge_dec.engine_name})\n"
            )
        )

    elif args.mode == "prune-context":
        raw_symbols = [s.strip() for s in (diff_content or prompt).split(",") if s.strip()]
        prune_rep = router.prune_context(prompt=prompt, symbols=raw_symbols)
        output_str = (
            prune_rep.model_dump_json(indent=2)
            if args.format == "json"
            else (
                f"\n✂️  Retained       : {prune_rep.retained_symbols} "
                f"(savings={prune_rep.savings_percentage:.1f}%, engine={prune_rep.engine_name})\n"
            )
        )

    elif args.mode == "skill-route":
        from corporate_engineer.system_one.skill_router import SystemOneSkillRouter

        skill_router = SystemOneSkillRouter(workspace_root=Path.cwd(), engine=engine)
        route_report = skill_router.route_top_k(prompt or "general engineering task", k=3)
        output_str = (
            route_report.model_dump_json(indent=2)
            if args.format == "json"
            else (
                f"\n🧭 Skills (top {len(route_report.candidates)}/{route_report.total_indexed} "
                f"indexadas, engine={route_report.engine_name}):\n"
                + "".join(
                    f"  - {c.name} [{c.bucket}] score={c.score:.1f}\n"
                    for c in route_report.candidates
                )
            )
        )

    else:  # triage
        report = router.triage_quality_gate(prompt=prompt, diff=diff_content)
        if args.format == "json":
            output_str = report.model_dump_json(indent=2)
        else:
            fb_line = (
                f"⚠️  Fallback      : {report.fallback_reason}\n" if report.fallback_reason else ""
            )
            output_str = (
                f"\n{'=' * 60}\n"
                f"🔬 SYSTEM-ONE QUALITY GATE TRIAGE (IMP-0013 / IMP-0014)\n"
                f"{'=' * 60}\n"
                f"🎯 Suggested Agent       : {report.suggested_agent or 'N/A'}\n"
                f"🚨 Risk Level             : {report.risk_level}\n"
                f"🛑 Requires Human Approval: {report.requires_human_approval}\n"
                f"⏱️  Duration               : {report.duration_ms:.2f} ms\n"
                f"⚙️  Engine                 : {report.engine_name}\n"
                f"{fb_line}"
                f"{'=' * 60}\n"
            )

    if args.output:
        out_p = Path(args.output).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(output_str, encoding="utf-8")
        print(f"✅ Relatório salvo em: {out_p}")
    else:
        print(output_str)

    return 0


def _run_dataset_calibration(args: argparse.Namespace) -> int:
    """Fit Platt/isotonic calibration over (prob, label) pairs and print the report (IMP-0095)."""
    from corporate_engineer.system_one.calibration import (
        calibration_report,
        load_calibration_pairs,
    )

    pairs_path = Path(args.input or "data/evals/calibration_pairs.jsonl")
    probabilities, labels = load_calibration_pairs(pairs_path)
    cal_report = calibration_report(probabilities, labels)
    if args.format == "json":
        print(cal_report.model_dump_json(indent=2))
    else:
        print(
            f"\n{'=' * 60}\n"
            f"🎯 NLI CALIBRATION REPORT (IMP-0095 / ADR-062)\n"
            f"{'=' * 60}\n"
            f"📊 Amostras           : {cal_report.samples}\n"
            f"📉 ECE  raw/platt/iso : {cal_report.ece_raw:.4f} / "
            f"{cal_report.ece_platt:.4f} / {cal_report.ece_isotonic:.4f}\n"
            f"🧮 Brier raw/platt/iso: {cal_report.brier_raw:.4f} / "
            f"{cal_report.brier_platt:.4f} / {cal_report.brier_isotonic:.4f}\n"
            f"{'=' * 60}\n"
        )
    return 0


def handle_dataset(args: argparse.Namespace) -> int:
    from corporate_engineer.system_one.dataset import SystemOneDatasetGenerator
    from corporate_engineer.system_one.repo_extractor import RepoDatasetExtractor
    from corporate_engineer.system_one.trainer import SystemOneTrainer

    if args.action == "active-learning":
        from corporate_engineer.system_one.active_learning import summarize_active_learning

        al_report = summarize_active_learning(
            Path.cwd() / "data" / "active_learning" / "low_confidence.jsonl"
        )
        if args.format == "json":
            print(al_report.model_dump_json(indent=2))
        else:
            print(
                f"\n{'=' * 60}\n"
                f"🎓 ACTIVE LEARNING — AMOSTRAS DE BAIXA CONFIANÇA (IMP-0051 / ADR-045)\n"
                f"{'=' * 60}\n"
                f"📊 Total de Amostras  : {al_report.total_samples}\n"
                f"📉 Abaixo do Floor    : {al_report.below_floor_count} "
                f"(threshold={al_report.threshold:.2f})\n"
                f"🧠 Por Engine         : {al_report.by_engine}\n"
                f"🏷️  Por Tipo          : {al_report.by_decision_type}\n"
                f"📄 Arquivo            : {al_report.output_path}\n"
                f"{'=' * 60}\n"
            )
        return 0

    if args.action == "calibration":
        return _run_dataset_calibration(args)

    if args.action == "extract-repo":
        extractor = RepoDatasetExtractor(workspace_root=Path.cwd())
        out_dir = args.output or "data/repo_splits"
        repo_report = extractor.export_repo_dataset(
            output_dir=out_dir,
            max_commits=int(getattr(args, "max_commits", 200)),
            since=getattr(args, "since", None),
            skip_merges=bool(getattr(args, "no_merges", False)),
        )
        if args.format == "json":
            print(repo_report.model_dump_json(indent=2))
        else:
            print(
                f"\n{'=' * 60}\n"
                f"📦 SYSTEM-ONE REPO DATASET EXTRAÍDO (IMP-0049 / ADR-042)\n"
                f"{'=' * 60}\n"
                f"📊 Total de Amostras : {repo_report.total_samples}\n"
                f"🔀 Splits            : {repo_report.split_counts}\n"
                f"🛡️  Secrets Descart.  : {repo_report.source_stats.secrets_redacted_or_dropped}\n"
                f"🔒 Checksum SHA-256  : {repo_report.hash_sha256[:16]}...\n"
                f"{'=' * 60}\n"
            )
        return 0

    if args.action == "recipe":
        raw_mode = str(getattr(args, "training_mode", "auto"))
        training_mode: Literal["auto", "nli", "causal_lm"] = (
            "nli" if raw_mode == "nli" else ("causal_lm" if raw_mode == "causal_lm" else "auto")
        )
        trainer = SystemOneTrainer(model_id=args.model, training_mode=training_mode)
        default_recipe_path = (
            "scripts/train_system_one_nli_colab.py"
            if trainer.training_mode == "nli"
            else "scripts/train_system_one_colab.py"
        )
        out_path = Path(args.output or default_recipe_path).resolve()
        trainer.save_recipe(out_path)
        print(
            f"\n{'=' * 60}\n"
            f"🚀 SYSTEM-ONE COLAB 1-CLICK RECIPE GERADA (IMP-0014 / IMP-0049)\n"
            f"{'=' * 60}\n"
            f"📄 Arquivo Salvo : {out_path}\n"
            f"🤖 Modelo Alvo   : {trainer.model_id} (modo: {trainer.training_mode})\n"
            f"💡 Instruções    : Abra no Google Colab (GPU T4 grátis), faça upload do dataset JSONL e execute!\n"
            f"{'=' * 60}\n"
        )
        return 0

    generator = SystemOneDatasetGenerator()
    out_file = Path(args.output or "data/system_one_dataset.jsonl").resolve()
    report = generator.export_dataset(
        output_path=out_file,
        agent_samples=args.samples,
        risk_samples=args.samples,
        commit_samples=args.samples,
        skip_samples=args.samples,
    )

    if args.format == "json":
        print(report.model_dump_json(indent=2))
    else:
        print(
            f"\n{'=' * 60}\n"
            f"📦 SYSTEM-ONE SYNTHETIC DATASET GERADO (IMP-0014)\n"
            f"{'=' * 60}\n"
            f"📊 Total de Amostras : {report.total_samples}\n"
            f"📁 Arquivo de Saída  : {report.export_path}\n"
            f"🔒 Checksum SHA-256  : {report.hash_sha256[:16]}...\n"
            f"📈 Distribuição      :\n"
        )
        for cat, count in report.task_distribution.items():
            print(f"   • {cat:<22}: {count} amostras")
        print(f"{'=' * 60}\n")

    return 0


def handle_benchmark(args: argparse.Namespace) -> int:
    from corporate_engineer.system_one.benchmark import SystemOneBenchmark

    bench = SystemOneBenchmark(dataset_path=args.dataset)
    report = bench.run(
        engines=args.engines,
        dataset_path=args.dataset,
        max_samples=args.max_samples,
        iterations=args.iterations,
        warmup=args.warmup,
    )

    if args.format == "json":
        output_str = report.model_dump_json(indent=2)
    elif args.format == "markdown":
        lines = [
            f"# System-One Benchmark Report ({report.timestamp})",
            f"- **Dataset**: `{report.dataset_path}` ({report.sample_count} samples)",
            f"- **Iterations**: {report.iterations}",
            f"- **Winner Latência**: 🏆 `{report.winner_latency}`",
            f"- **Winner Acurácia**: 🎯 `{report.winner_accuracy}`",
            "",
            "| Motor | Acurácia (%) | P50 (ms) | P95 (ms) | P99 (ms) | Média (ms) | Throughput (RPS) |",
            "|---|---|---|---|---|---|---|",
        ]
        for name, res in report.engines.items():
            lines.append(
                f"| `{name}` | {res.accuracy_percent}% | {res.latency.p50_ms} | "
                f"{res.latency.p95_ms} | {res.latency.p99_ms} | {res.latency.mean_ms} | "
                f"{res.throughput_rps} |"
            )
        lines.append("")
        lines.append("### Recomendações:")
        for rec in report.recommendations:
            lines.append(f"- {rec}")
        output_str = "\n".join(lines)
    else:
        lines = [
            f"\n{'=' * 75}",
            "⚡  SYSTEM-ONE AUTONOMOUS BENCHMARK & EVAL HARNESS (IMP-0015)",
            f"{'=' * 75}",
            f"📁 Dataset           : {report.dataset_path} ({report.sample_count} amostras)",
            f"🔄 Iterações         : {report.iterations}",
            f"🏆 Vencedor Latência : {report.winner_latency}",
            f"🎯 Vencedor Acurácia : {report.winner_accuracy}",
            f"{'-' * 75}",
            f"{'MOTOR':<12} {'ACURÁCIA':<12} {'P50 (ms)':<10} {'P95 (ms)':<10} {'P99 (ms)':<10} {'THROUGHPUT':<12}",
            f"{'-' * 75}",
        ]
        for name, res in report.engines.items():
            acc_str = f"{res.accuracy_percent}%"
            p50_str = f"{res.latency.p50_ms:.3f}"
            p95_str = f"{res.latency.p95_ms:.3f}"
            p99_str = f"{res.latency.p99_ms:.3f}"
            rps_str = f"{res.throughput_rps:.1f} rps"
            lines.append(
                f"{name:<12} {acc_str:<12} {p50_str:<10} {p95_str:<10} {p99_str:<10} {rps_str:<12}"
            )
        lines.append(f"{'-' * 75}")
        lines.append("💡 Recomendações:")
        for rec in report.recommendations:
            lines.append(f"   • {rec}")
        lines.append(f"{'=' * 75}\n")
        output_str = "\n".join(lines)

    if args.output:
        out_p = Path(args.output)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(output_str, encoding="utf-8")
        print(f"[✓] Benchmark report exported to {args.output}")

    print(output_str)
    return 0
