"""
Orchestrator CLI Commands (run, dag, swarm, anticipate).
Modular domain command package decomposed according to ADR-026 / IMP-0023.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from corporate_engineer.models import RunExecutionStatus, TaskInput
from corporate_engineer.orchestrator.graph import (
    PIPELINE_PHASES,
    PIPELINE_TRANSITIONS,
    AutonomousEngineeringGraph,
)

# Single source of truth lives in orchestrator/graph.py (IMP-0052 / ADR-044).
DAG_PHASES = list(PIPELINE_PHASES)
DAG_TRANSITIONS = [dict(item) for item in PIPELINE_TRANSITIONS]


def register_run_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `run` command."""
    run_parser = subparsers.add_parser("run", help="Run an autonomous engineering task")
    run_parser.add_argument("--ticket", required=True, help="Ticket ID (e.g. JIRA-101)")
    run_parser.add_argument("--task", required=True, help="Task description")
    run_parser.add_argument("--workspace", default=".", help="Workspace path")
    run_parser.add_argument("--max-turns", type=int, default=20, help="Max iteration turns")
    run_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run in safe simulation mode without mutating repository source files",
    )
    run_parser.add_argument(
        "--strict-audit",
        action=argparse.BooleanOptionalAction,
        default=None,
        help="Run strict test suite verification in audit gate (default: on for live, off for --dry-run)",
    )
    run_parser.add_argument(
        "--interactive-gates",
        action="store_true",
        help="Prompt human at Gate 1 and Gate 2 after Frontier Staff Advisor brief (IMP-0059)",
    )
    run_parser.add_argument(
        "--auto-approve-gates",
        action="store_true",
        help="Explicitly auto-approve Gates without a handler (never overrides advisor DENY)",
    )
    run_parser.add_argument(
        "--create-pr",
        action="store_true",
        help="Create the GitHub Pull Request automatically at DELIVER (requires gh auth)",
    )
    run_parser.add_argument(
        "--allow-web-auth",
        action="store_true",
        help="Allow browser OAuth login (gh auth login --web) when no GitHub session exists",
    )
    run_parser.add_argument(
        "--executor",
        default=None,
        help="Code executor for live run (default: opencode; use 'none' to disable). IMP-0136.",
    )
    run_parser.add_argument(
        "--format",
        choices=["text", "json", "markdown"],
        default="text",
        help="Output report format (default: text)",
    )
    run_parser.add_argument(
        "--output",
        default=None,
        help="Optional file path to export execution report",
    )
    return run_parser


def register_dag_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `dag` command."""
    dag_parser = subparsers.add_parser("dag", help="Inspect and operate agent orchestrator DAG")
    dag_parser.add_argument(
        "--show-phases", action="store_true", help="Display FSM lifecycle phases and transitions"
    )
    dag_parser.add_argument(
        "--checkpoints", action="store_true", help="List saved state checkpoints in workspace"
    )
    dag_parser.add_argument(
        "--workspace", default=".", help="Workspace path to inspect checkpoints"
    )
    dag_parser.add_argument(
        "--mermaid",
        action="store_true",
        help="Export FSM lifecycle or checkpoints as Mermaid flowchart",
    )
    dag_parser.add_argument(
        "--trace",
        action="store_true",
        help="Emit OpenTelemetry execution trace for DAG",
    )
    dag_parser.add_argument(
        "--format", choices=["text", "json"], default="text", help="Output format"
    )
    dag_parser.add_argument("--output", default=None, help="Optional file path to write output")
    return dag_parser


def register_swarm_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `swarm` command."""
    swarm_parser = subparsers.add_parser(
        "swarm",
        help="Multi-Agent Swarm Coordinator via MCP Hub (IMP-0016)",
    )
    swarm_parser.add_argument(
        "--goal",
        default="Revisão Tripartite de Arquitetura e Qualidade",
        help="Main goal or directive for the agent swarm",
    )
    swarm_parser.add_argument(
        "--roles",
        nargs="+",
        default=["architect", "security-reviewer", "code-reviewer"],
        help="Specialized agent roles to deploy in the swarm",
    )
    swarm_parser.add_argument(
        "--mode",
        choices=["fanout", "consensus"],
        default="fanout",
        help="Swarm execution mode: fanout (concurrent tasks) or consensus (multi-perspective review)",
    )
    swarm_parser.add_argument(
        "--target",
        default="",
        help="Target artifact, module or description for consensus review",
    )
    swarm_parser.add_argument(
        "--workers",
        type=int,
        default=4,
        help="Max concurrent worker threads (default: 4)",
    )
    swarm_parser.add_argument(
        "--llm",
        action=argparse.BooleanOptionalAction,
        default=None,
        help=(
            "Use the LLM-backed swarm executor via the local OpenCode server "
            "(IMP-0078). Default: auto-detect the harness session; "
            "--no-llm forces deterministic analyzers"
        ),
    )
    swarm_parser.add_argument(
        "--format",
        choices=["text", "json", "markdown"],
        default="text",
        help="Output format: text, json, or markdown (default: text)",
    )
    swarm_parser.add_argument(
        "--output",
        default=None,
        help="Optional file path to export swarm goal report",
    )
    return swarm_parser


def register_anticipate_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `anticipate` command."""
    anticipate_parser = subparsers.add_parser(
        "anticipate",
        help="Proactive Anticipation Engine (2 passos à frente) (IMP-0025)",
    )
    anticipate_parser.add_argument("prompt", help="Prompt or task to anticipate")
    anticipate_parser.add_argument(
        "--format",
        choices=["text", "json", "markdown"],
        default="markdown",
        help="Output format: text, json, or markdown (default: markdown)",
    )
    anticipate_parser.add_argument(
        "--workspace",
        "-w",
        default=".",
        help="Workspace path for AST and code context (default: .)",
    )
    anticipate_parser.add_argument(
        "--output",
        "-o",
        default=None,
        help="Optional file path to write anticipation plan",
    )
    return anticipate_parser


def register_dialectic_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `dialectic` command (IMP-0026)."""
    dialectic_parser = subparsers.add_parser(
        "dialectic",
        help="Tri-Phase Adversarial Loop (Red Team 1.5 -> Transcendence 1.6 -> Re-Verification 1.7) (IMP-0026)",
    )
    dialectic_parser.add_argument(
        "prompt", help="Plan, architecture, or prompt to dialectically evaluate"
    )
    dialectic_parser.add_argument(
        "--format",
        choices=["text", "json", "markdown"],
        default="text",
        help="Output format: text, json, or markdown (default: text)",
    )
    dialectic_parser.add_argument(
        "--force-attack",
        action="store_true",
        help="Force full adversarial attack bypassing fast-path",
    )
    dialectic_parser.add_argument(
        "--risk-level",
        choices=["LOW", "MEDIUM", "HIGH", "CRITICAL"],
        default="MEDIUM",
        help="Target risk level (default: MEDIUM)",
    )
    dialectic_parser.add_argument(
        "--evidence-from-git",
        action="store_true",
        help="Collect objective git working-tree evidence to justify NON_APPLICABLE axes (IMP-0054)",
    )
    dialectic_parser.add_argument(
        "--target-file",
        dest="target_files",
        action="append",
        default=None,
        help="Workspace file used to build executable hardening probes (repeatable) (IMP-0066)",
    )
    dialectic_parser.add_argument(
        "--execute-chaos",
        action="store_true",
        help="Execute the generated Chaos Matrix probes (AST/pytest with timeout) (IMP-0060)",
    )
    dialectic_parser.add_argument(
        "--output",
        "-o",
        default=None,
        help="Optional file path to export dialectical evaluation",
    )
    return dialectic_parser


def register_staff_brief_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `staff-brief` command (IMP-0045)."""
    brief_parser = subparsers.add_parser(
        "staff-brief",
        help="Generate adaptive Staff Tech Lead & Mentor brief + interview STAR defense (IMP-0045)",
    )
    brief_parser.add_argument("topic", help="Decision, ticket, or architectural topic to evaluate")
    brief_parser.add_argument(
        "--risk-level",
        choices=["LOW", "MEDIUM", "HIGH", "CRITICAL"],
        default="MEDIUM",
        help="Risk tier controlling adaptive depth (default: MEDIUM)",
    )
    brief_parser.add_argument(
        "--domain",
        default=None,
        help="Optional domain override (mcp, orchestrator, rag, quality, mentor)",
    )
    brief_parser.add_argument(
        "--files",
        nargs="*",
        default=[],
        help="Optional relative file paths for AST/BlastRadius evidence",
    )
    brief_parser.add_argument(
        "--workspace",
        "-w",
        default=".",
        help="Workspace root path (default: .)",
    )
    brief_parser.add_argument(
        "--quiz-answer",
        default=None,
        help="Optional Active Recall answer to calibrate against Senior/Staff bar",
    )
    brief_parser.add_argument(
        "--format",
        choices=["text", "json", "markdown"],
        default="markdown",
        help="Output format: text, json, or markdown (default: markdown)",
    )
    brief_parser.add_argument(
        "--output",
        "-o",
        default=None,
        help="Optional file path to export Staff brief",
    )
    return brief_parser


def handle_run(args: argparse.Namespace) -> int:
    task = TaskInput(
        ticket_id=args.ticket,
        description=args.task,
        workspace_path=str(Path(args.workspace).resolve()),
        max_iterations=args.max_turns,
    )
    graph = AutonomousEngineeringGraph(task=task)
    dry_run = getattr(args, "dry_run", False)
    strict_audit_arg = getattr(args, "strict_audit", None)
    strict_audit = (not dry_run) if strict_audit_arg is None else bool(strict_audit_arg)
    interactive_gates = getattr(args, "interactive_gates", False)
    fmt = getattr(args, "format", "text")
    output_path = getattr(args, "output", None)

    gate_handler = None
    if interactive_gates:
        from corporate_engineer.cli.commands.advisor import build_interactive_cli_gate_handler

        gate_handler = build_interactive_cli_gate_handler()

    code_executor = None
    if not dry_run:
        from corporate_engineer.orchestrator.code_executor import (
            CodeExecutorError,
            resolve_code_executor,
        )

        try:
            code_executor = resolve_code_executor(
                workspace_root=task.workspace_path,
                executor_name=getattr(args, "executor", None),
            )
        except CodeExecutorError as exc:
            print(f"❌ Code executor unavailable: {exc}")
            print(f"➡️  Action: {exc.action_required}")
            return 1

    # Executa o ciclo de vida completo autônomo
    report = graph.run_pipeline(
        dry_run=dry_run,
        auto_deliver=True,
        strict_audit=strict_audit,
        code_executor=code_executor,
        gate_handler=gate_handler,
        auto_approve_gates=getattr(args, "auto_approve_gates", False),
        create_pr=getattr(args, "create_pr", False),
        allow_web_auth=getattr(args, "allow_web_auth", False),
    )

    if fmt == "json":
        output_str = report.model_dump_json(indent=2)
    elif fmt == "markdown":
        warning_section = (
            "\n## Avisos\n" + "\n".join(f"- {w}" for w in report.warnings) + "\n"
            if report.warnings
            else ""
        )
        output_str = (
            f"# Relatório de Execução de Engenharia Autônoma: {report.ticket_id}\n\n"
            f"- **Ticket**: `{report.ticket_id}`\n"
            f"- **Status**: `{report.status}`\n"
            f"- **Fase Final**: `{report.final_phase}`\n"
            f"- **Iterações**: {report.iterations}\n"
            f"- **Modo**: {'Simulação (Dry-Run)' if report.dry_run else 'Produção (Live)'}\n"
            f"- **Simulado**: `{report.is_simulated}`\n"
            f"- **Auditoria de Qualidade**: {'APROVADA' if report.audit_passed else 'REPROVADA'}\n"
            f"- **Duração**: {report.duration_seconds}s\n\n"
            f"## Checkpoints Salvos\n"
            + "\n".join(f"- `{cp}`" for cp in report.checkpoints_created)
            + warning_section
            + f"\n## Plano Refinado\n```text\n{report.refined_plan}\n```\n"
        )
    else:
        lines = [
            f"🚀 Iniciando Engenheiro Autônomo para o ticket: {task.ticket_id}",
            f"📝 Descrição: {task.description}",
            "🔄 Fase Inicial: PLANNING",
            "✅ Grafo inicializado com sucesso.",
            f"⚡ Executando ciclo de vida: PLANNING -> RED_TEAM -> TRANSCENDENCE -> REVERIFY -> TDD -> IMPLEMENT -> AUDIT -> {report.final_phase}",
            f"📊 Status Final: {report.status} (Fase: {report.final_phase} | Simulado: {report.is_simulated})",
            f"⏱️ Duração: {report.duration_seconds}s | Iterações: {report.iterations}",
            f"💾 Checkpoints Gerados ({len(report.checkpoints_created)}): {', '.join(report.checkpoints_created)}",
        ]
        for warning in report.warnings:
            lines.append(f"⚠️ Aviso: {warning}")
        if report.audit_passed:
            lines.append("🛡️ Portão de Auditoria & Pre-Flight: PASS")
        else:
            lines.append("⚠️ Portão de Auditoria: FAILED")
        output_str = "\n".join(lines)

    if output_path:
        out_p = Path(output_path).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(output_str, encoding="utf-8")
        if fmt != "json":
            print(f"✅ Relatório de execução salvo com sucesso em: {out_p}")
    else:
        print(output_str)

    return (
        0
        if report.status in (RunExecutionStatus.SUCCESS, RunExecutionStatus.DRY_RUN_SIMULATED)
        else 1
    )


def handle_dag(args: argparse.Namespace) -> int:
    from corporate_engineer.cli.commands.telemetry import _print_trace_report

    if getattr(args, "trace", False):
        ws = Path(getattr(args, "workspace", ".")).resolve()
        task = TaskInput(
            ticket_id="TRACE-DAG",
            description="Simulated DAG trace execution",
            workspace_path=str(ws),
            max_iterations=1,
        )
        graph = AutonomousEngineeringGraph(task=task)
        graph.execute_step()
        report = graph.get_trace_report()
        _print_trace_report(
            report, format_type=args.format, output_path=getattr(args, "output", None)
        )
        return 0

    if getattr(args, "mermaid", False):
        if getattr(args, "checkpoints", False):
            ws = Path(getattr(args, "workspace", ".")).resolve()
            checkpoints = AutonomousEngineeringGraph.list_checkpoints(ws)
            output_str = AutonomousEngineeringGraph.checkpoints_to_mermaid(checkpoints)
        else:
            output_str = AutonomousEngineeringGraph.fsm_to_mermaid()

        if getattr(args, "output", None):
            out_p = Path(args.output).resolve()
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(output_str, encoding="utf-8")
            print(f"✅ Diagrama Mermaid salvo com sucesso em: {out_p}")
        else:
            print(output_str)
        return 0

    if getattr(args, "checkpoints", False):
        ws = Path(getattr(args, "workspace", ".")).resolve()
        checkpoints = AutonomousEngineeringGraph.list_checkpoints(ws)
        if args.format == "json":
            output_str = json.dumps({"workspace": str(ws), "checkpoints": checkpoints}, indent=2)
        else:
            lines = [f"📦 Checkpoints salvos em: {ws}"]
            if not checkpoints:
                lines.append("  (Nenhum checkpoint encontrado)")
            for cp in checkpoints:
                ticket = cp.get("ticket_id") or "N/A"
                phase = cp.get("phase") or "N/A"
                iter_cnt = cp.get("iteration_count", 0)
                lines.append(
                    f"  - [{ticket}] {cp['filename']} (Fase: {phase}, Iteração: {iter_cnt})"
                )
            output_str = "\n".join(lines)

        if getattr(args, "output", None):
            out_p = Path(args.output).resolve()
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(output_str, encoding="utf-8")
            print(f"✅ Saída salva com sucesso em: {out_p}")
        else:
            print(output_str)
        return 0

    if args.format == "json":
        payload = {
            "phases": DAG_PHASES,
            "transitions": DAG_TRANSITIONS,
        }
        output_str = json.dumps(payload, indent=2)
    else:
        lines = ["📊 Ciclo de Vida e Fases da Orquestração DAG:"]
        for idx, phase in enumerate(DAG_PHASES, start=1):
            lines.append(f"  {idx}. {phase}")
        lines.append("\n🔀 Transições Válidas:")
        for t in DAG_TRANSITIONS:
            lines.append(f"  [{t['from']}] --({t['trigger']})--> [{t['to']}]")
        output_str = "\n".join(lines)

    if getattr(args, "output", None):
        out_p = Path(args.output).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(output_str, encoding="utf-8")
        print(f"✅ Saída salva com sucesso em: {out_p}")
    else:
        print(output_str)
    return 0


def handle_swarm(args: argparse.Namespace) -> int:
    from corporate_engineer.orchestrator.swarm import SwarmCoordinator

    coordinator = SwarmCoordinator()

    llm_flag = getattr(args, "llm", None)
    llm_active = False
    llm_model_ref = ""
    if llm_flag is not False:
        from corporate_engineer.orchestrator.swarm_llm import (
            build_swarm_llm_executor_for,
            resolve_swarm_llm_settings,
        )

        settings = resolve_swarm_llm_settings()
        if llm_flag is True:
            settings = settings.model_copy(update={"enabled": True})
        executor = build_swarm_llm_executor_for(coordinator, settings=settings)
        if executor is not None:
            coordinator.role_executor = executor
            llm_active = True
            llm_model_ref = settings.model_ref

    if args.mode == "consensus":
        target = args.target or args.goal
        report = coordinator.run_consensus(
            target_description=target,
            reviewer_roles=args.roles,
            max_workers=args.workers,
        )
    else:
        subtasks = [{"role": role, "task": f"{args.goal} - foco em {role}"} for role in args.roles]
        report = coordinator.run_fan_out(
            goal=args.goal,
            subtasks=subtasks,
            max_workers=args.workers,
        )

    if args.format == "json":
        output_str = report.model_dump_json(indent=2)
    elif args.format == "markdown":
        lines = [
            f"# Swarm Goal Report: {report.goal}",
            f"- **Swarm**: `{report.swarm_name}` (`{report.execution_mode}`)",
            (
                f"- **Agentes**: {report.total_agents} "
                f"({report.successful_tasks} sucessos, {report.failed_tasks} falhas, "
                f"{report.skipped_tasks} ignoradas)"
            ),
            f"- **Tempo Total**: {report.execution_time_ms} ms",
            f"- **LLM Swarm**: active={llm_active} model={llm_model_ref or 'deterministic'}",
            f"- **Consenso**: {report.aggregated_consensus}",
            "",
            "## Pareceres dos Especialistas",
            "| Agente | Papel | Status | Latência (ms) | Parecer |",
            "|---|---|---|---|---|",
        ]
        for res in report.results:
            if res.status == "SKIPPED":
                status_symbol = "⏭️ SKIPPED"
            elif res.success:
                status_symbol = "✅"
            else:
                status_symbol = "❌"
            lines.append(
                f"| `{res.agent_id}` | `{res.role}` | {status_symbol} | {res.execution_time_ms} | {res.output} |"
            )
        lines.append("")
        lines.append("## Recomendações:")
        for rec in report.recommendations:
            lines.append(f"- {rec}")
        output_str = "\n".join(lines)
    else:
        lines = [
            f"\n{'=' * 75}",
            "🐝  MULTI-AGENT SWARM COORDINATOR VIA MCP HUB (IMP-0016)",
            f"{'=' * 75}",
            f"🎯 Meta Geral      : {report.goal}",
            (
                f"👥 Agentes Ativos  : {report.total_agents} "
                f"({report.successful_tasks} concluídas, {report.failed_tasks} falhas, "
                f"{report.skipped_tasks} skipped)"
            ),
            f"⏱️  Tempo Total     : {report.execution_time_ms} ms",
            f"⚖️  Consenso        : {report.aggregated_consensus}",
            f"{'-' * 75}",
            f"{'AGENTE':<10} {'PAPEL':<20} {'STATUS':<8} {'TEMPO (ms)':<12} {'PARECER RESUMIDO'}",
            f"{'-' * 75}",
        ]
        for res in report.results:
            if res.status == "SKIPPED":
                status_text = "SKIPPED"
            elif res.success:
                status_text = "OK"
            else:
                status_text = "ERRO"
            short_out = (res.output[:45] + "...") if len(res.output) > 45 else res.output
            lines.append(
                f"{res.agent_id:<10} {res.role:<20} {status_text:<8} {res.execution_time_ms:<12.3f} {short_out}"
            )
        lines.append(f"{'-' * 75}")
        lines.append("💡 Recomendações do Enxame:")
        for rec in report.recommendations:
            lines.append(f"   • {rec}")
        lines.append(f"{'=' * 75}\n")
        output_str = "\n".join(lines)

    if args.output:
        out_p = Path(args.output)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(output_str, encoding="utf-8")
        print(f"[✓] Swarm report exported to {args.output}")

    print(output_str)
    return 0


def handle_anticipate(args: argparse.Namespace) -> int:
    from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator

    workspace = Path(args.workspace).resolve()
    anticipator = ProactiveAnticipator(workspace_path=workspace)
    plan = anticipator.anticipate(args.prompt)

    fmt = getattr(args, "format", "markdown")
    if fmt == "json":
        output_text = plan.model_dump_json(indent=2)
    elif fmt == "markdown":
        output_text = anticipator.format_markdown(plan)
    else:
        fb_block = (
            "\nFallbacks:\n" + "\n".join(f"- {w}" for w in plan.fallback_warnings)
            if plan.fallback_warnings
            else ""
        )
        output_text = (
            f"Domínio: {plan.target_domain} | Risco: {plan.risk_level}\n"
            f"Passo 1 ({plan.step_immediate_1.phase}): {plan.step_immediate_1.action}\n"
            f"Passo 2 ({plan.step_subsequent_2.phase}): {plan.step_subsequent_2.action}\n"
            f"{fb_block}"
        )

    out_file = getattr(args, "output", None)
    if out_file:
        Path(out_file).write_text(output_text, encoding="utf-8")
        print(f"Plano antecipatório exportado para: {out_file}")
    else:
        print(output_text)

    return 0


def handle_dialectic(args: argparse.Namespace) -> int:
    from corporate_engineer.models import RedTeamVerdictStatus
    from corporate_engineer.orchestrator.adversarial import (
        AdversarialLoopCoordinator,
        ChaosMatrixExecutor,
        collect_git_evidence,
    )

    coord = AdversarialLoopCoordinator()
    evidence = (
        collect_git_evidence(Path.cwd()) if getattr(args, "evidence_from_git", False) else None
    )
    res = coord.run_dialectical_loop(
        plan_id="CLI-DIALECTIC",
        plan_text=args.prompt,
        risk_level=getattr(args, "risk_level", "MEDIUM"),
        force_attack=getattr(args, "force_attack", False),
        evidence=evidence,
        target_files=getattr(args, "target_files", None),
    )

    chaos_execution = []
    if getattr(args, "execute_chaos", False):
        chaos_execution = ChaosMatrixExecutor(workspace_root=Path.cwd()).execute_matrix(
            res.verdict.chaos_matrix
        )

    fmt = getattr(args, "format", "text")
    if fmt == "json":
        payload = res.model_dump()
        if chaos_execution:
            payload["chaos_execution"] = [item.model_dump() for item in chaos_execution]
        output_text = json.dumps(payload, indent=2, ensure_ascii=False, default=str)
    elif fmt == "markdown":
        lines = [
            "# Tri-Phase Adversarial Loop Report (IMP-0026 / ADR-028)",
            f"- **Status**: `{res.verdict.status.value}`",
            f"- **Duração**: `{res.duration_ms:.2f} ms`",
            f"- **Vulnerabilidades Iniciais**: {res.initial_attack.total_vulnerabilities}",
            f"- **Severidade Máxima**: `{res.initial_attack.highest_severity.value}`",
            f"- **Bloqueado Inicialmente**: {'SIM' if res.initial_attack.is_blocked else 'NÃO'}",
            "",
            "## Matriz Obrigatória de Chaos Tests (TDD)",
        ]
        for c in res.verdict.chaos_matrix:
            lines.append(f"- **[{c.case_id}]** `{c.tdd_scenario}`: {c.expected_behavior}")
        if chaos_execution:
            lines.append("")
            lines.append("## Execução da Chaos Matrix (IMP-0060)")
            lines.extend(
                f"- **[{item.case_id}]** `{item.status.value}`: {item.detail}"
                for item in chaos_execution
            )
        output_text = "\n".join(lines)
    else:
        lines = [
            f"\n{'=' * 70}",
            "⚔️  TRI-PHASE ADVERSARIAL LOOP (RED TEAM 1.5 → TRANSCENDÊNCIA 1.6 → VERIFICAÇÃO 1.7)",
            f"{'=' * 70}",
            f"🎯 Status Final          : {res.verdict.status.value}",
            f"⏱️  Tempo de Execução     : {res.duration_ms:.2f} ms",
            f"🚨 Vulnerabilidades Fase 1.5: {res.initial_attack.total_vulnerabilities} (Max: {res.initial_attack.highest_severity.value})",
            f"🛡️  Invariantes Fase 1.6  : {len(res.transcendence.structural_invariants) if res.transcendence else 0}",
            f"✅ Re-Verificação Fase 1.7: {'APROVADO (0 bloqueios)' if not res.re_verification or not res.re_verification.is_blocked else 'BLOQUEADO'}",
            f"{'-' * 70}",
            f"🧪 MATRIZ DE CHAOS TESTS ({len(res.verdict.chaos_matrix)} cenários obrigatórios para TDD):",
        ]
        for c in res.verdict.chaos_matrix:
            lines.append(f"   • [{c.case_id}] {c.tdd_scenario}")
            lines.append(f"     👉 Gatilho : {c.injection_trigger}")
            lines.append(f"     👉 Esperado: {c.expected_behavior}")
        if chaos_execution:
            lines.append(f"⚙️  EXECUÇÃO DA CHAOS MATRIX ({len(chaos_execution)} probes):")
            for item in chaos_execution:
                lines.append(f"   • [{item.case_id}] {item.status.value}: {item.detail}")
        lines.append(f"{'=' * 70}\n")
        output_text = "\n".join(lines)

    out_file = getattr(args, "output", None)
    if out_file:
        Path(out_file).write_text(output_text, encoding="utf-8")
        print(f"Relatório dialético exportado para: {out_file}")
    else:
        print(output_text)

    return (
        0
        if res.verdict.status in (RedTeamVerdictStatus.VERIFIED, RedTeamVerdictStatus.BYPASSED)
        else 1
    )


def handle_staff_brief(args: argparse.Namespace) -> int:
    """Handle `staff-brief` CLI subcommand (IMP-0045)."""
    from corporate_engineer.orchestrator.staff_mentor import (
        StaffMentorEngine,
        format_report_payload,
    )

    workspace = Path(args.workspace).resolve()
    engine = StaffMentorEngine(workspace_root=workspace)
    report = engine.build_brief(
        topic=args.topic,
        risk_level=getattr(args, "risk_level", "MEDIUM"),
        domain=getattr(args, "domain", None),
        target_files=list(getattr(args, "files", []) or []),
    )

    quiz_answer = getattr(args, "quiz_answer", None)
    quiz_feedback = None
    if quiz_answer is not None and report.quiz_challenge is not None:
        quiz_feedback = engine.evaluate_quiz_answer(report.quiz_challenge, str(quiz_answer))

    fmt = getattr(args, "format", "markdown")
    if fmt == "json":
        output_text = json.dumps(
            format_report_payload(report, quiz_feedback=quiz_feedback),
            indent=2,
            ensure_ascii=False,
        )
    elif fmt == "markdown":
        output_text = engine.format_markdown(report)
        if quiz_feedback is not None:
            output_text += (
                f"\n\n### 📋 Calibragem Banca Staff ({quiz_feedback.score_out_of_10}/10 | "
                f"{'APROVADO' if quiz_feedback.passed_staff_bar else 'REFORÇAR'})\n"
                f"- **Resposta Lapidada**: {quiz_feedback.polished_answer}"
            )
    else:
        lines = [
            f"StaffMentor | Domínio: {report.domain} | Risco: {report.risk_level} | Profundidade: {report.depth.value}",
            f"Evidências: {report.evidence_summary}",
            f"Dica Principal: {report.production_tips[0].title} — {report.production_tips[0].production_trick}",
        ]
        if quiz_feedback is not None:
            lines.append(
                f"Quiz Staff: {quiz_feedback.score_out_of_10}/10 (passed={quiz_feedback.passed_staff_bar})"
            )
        output_text = "\n".join(lines)

    out_file = getattr(args, "output", None)
    if out_file:
        out_p = Path(out_file)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(output_text, encoding="utf-8")
        print(f"Staff brief exportado para: {out_file}")
    else:
        print(output_text)

    return 0
