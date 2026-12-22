"""
Quality and Verification CLI Commands (audit, test-surgical, fix, clean).
Modular domain command package decomposed according to ADR-026 / IMP-0023.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

from corporate_engineer.quality.contract_enforcer import ContractEnforcer
from corporate_engineer.quality.gate import (
    DEFAULT_FULL_SUITE_TIMEOUT_SECONDS,
    QualityGateRunner,
    resolve_test_timeout,
)
from corporate_engineer.quality.mutation import ASTMutationEngine
from corporate_engineer.quality.phase_contract import PhaseContractAuditor
from corporate_engineer.quality.reality_auditor import (
    RealityAuditEngine,
    format_reality_report,
)
from corporate_engineer.quality.structural_budget import StructuralBudgetAuditor


def register_audit_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `audit` command."""
    audit_parser = subparsers.add_parser("audit", help="Run pre-flight security and quality audit")
    audit_parser.add_argument("--path", default=".", help="Path to audit")
    audit_parser.add_argument(
        "--format", choices=["text", "json"], default="text", help="Output format"
    )
    audit_parser.add_argument(
        "--strict", action="store_true", help="Run strict checks including test suite verification"
    )
    audit_parser.add_argument(
        "--wiring",
        action="store_true",
        help="Run capability auto-wiring audit to detect unwired or orphan modules (IMP-0029)",
    )
    audit_parser.add_argument(
        "--reality",
        action="store_true",
        help="Run the anti-theater reality audit across harnesses and capabilities (IMP-0058)",
    )
    audit_parser.add_argument(
        "--phases",
        action="store_true",
        help="Run the executable phase-order contract audit (IMP-0064)",
    )
    audit_parser.add_argument(
        "--structure",
        action="store_true",
        help="Run the structural budget audit with ratchet baseline (IMP-0069 / ADR-061)",
    )
    audit_parser.add_argument(
        "--contracts",
        action="store_true",
        help="Run executable governance contracts (branch, commit, PR doc, state, ADR, registries) (IMP-0065)",
    )
    audit_parser.add_argument(
        "--contracts-scope",
        choices=["all", "commit", "message", "push", "stop", "docs"],
        default="all",
        help="Which contract scope to enforce (default: all)",
    )
    audit_parser.add_argument(
        "--contracts-message",
        default=None,
        help="Commit message to validate for the conventional-commit contract",
    )
    audit_parser.add_argument(
        "--mutation",
        action="store_true",
        help="Run AST mutation testing to evaluate test suite quality",
    )
    audit_parser.add_argument("--target-file", default=None, help="Specific source file to mutate")
    audit_parser.add_argument(
        "--max-mutants", type=int, default=10, help="Maximum number of mutants to test"
    )
    audit_parser.add_argument(
        "--test-marker",
        default=None,
        help="Pytest -m marker expression scoping the strict test tier (e.g. 'not slow') (IMP-0054)",
    )
    audit_parser.add_argument(
        "--workers",
        default=None,
        help="Optional pytest-xdist worker count (e.g. 'auto' or '4') when --strict is enabled (IMP-0060)",
    )
    return audit_parser


def register_test_surgical_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `test-surgical` command."""
    surgical_parser = subparsers.add_parser(
        "test-surgical",
        help="Run surgical testing by detecting Git diff and computing affected tests via blast radius",
    )
    surgical_parser.add_argument(
        "--base-branch", default="main", help="Base Git branch for comparison (default: main)"
    )
    surgical_parser.add_argument(
        "--depth",
        type=int,
        default=3,
        help="Max transitive blast radius propagation depth (default: 3)",
    )
    surgical_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Print affected tests and test command without executing",
    )
    surgical_parser.add_argument(
        "--fallback-all",
        action="store_true",
        help="Fallback to running all tests if changes exist but no tests match",
    )
    surgical_parser.add_argument("--workspace", default=".", help="Workspace path (default: .)")
    surgical_parser.add_argument(
        "--format", choices=["text", "json"], default="text", help="Output format (default: text)"
    )
    surgical_parser.add_argument(
        "--output", default=None, help="Optional file path to write output"
    )
    surgical_parser.add_argument(
        "pytest_extra_args", nargs="*", help="Optional extra arguments passed directly to pytest"
    )
    return surgical_parser


def register_fix_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `fix` command."""
    fix_parser = subparsers.add_parser(
        "fix",
        help="AST auto-refactor and self-healing code remediation engine (IMP-0012)",
    )
    fix_parser.add_argument(
        "--path",
        default=".",
        help="Target file or directory to auto-refactor (default: .)",
    )
    fix_parser.add_argument(
        "--auto",
        action="store_true",
        help="Automatically apply and write fixes to source files",
    )
    fix_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate fixes and display diff without writing to disk",
    )
    fix_parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)",
    )
    fix_parser.add_argument(
        "--output",
        default=None,
        help="Optional file path to write fix report",
    )
    return fix_parser


def register_clean_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `clean` command."""
    clean_parser = subparsers.add_parser(
        "clean",
        help="Safe storage optimizer and disk hygiene engine (ADR-014)",
    )
    clean_parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Simulate cleanup and display space to be freed without deleting",
    )
    clean_parser.add_argument(
        "--format",
        choices=["text", "json"],
        default="text",
        help="Output format (default: text)",
    )
    return clean_parser


def register_doctor_parser(subparsers: Any) -> argparse.ArgumentParser:
    """Register parser for `doctor` command."""
    doctor_parser = subparsers.add_parser(
        "doctor",
        help="Run EnvironmentDoctor diagnostics and safe-scope auto-remediation (IMP-0048)",
    )
    doctor_parser.add_argument(
        "--workspace",
        default=".",
        help="Workspace root path (default: .)",
    )
    doctor_parser.add_argument(
        "--fix",
        action="store_true",
        help="Auto-remediate SAFE_LOCAL environment gaps (e.g. msvc-runtime in .venv) and re-verify",
    )
    doctor_parser.add_argument(
        "--no-cache",
        action="store_true",
        help="Bypass in-process EnvironmentDoctor cache and force fresh probes",
    )
    doctor_parser.add_argument(
        "--format",
        choices=["text", "json", "markdown"],
        default="text",
        help="Output format: text, json, or markdown (default: text)",
    )
    doctor_parser.add_argument(
        "--output",
        default=None,
        help="Optional file path to write doctor report",
    )
    return doctor_parser


_FAILURE_EXCERPT_MAX_LINES = 10


def _test_failure_excerpt(
    stdout: str, stderr: str = "", max_lines: int = _FAILURE_EXCERPT_MAX_LINES
) -> list[str]:
    """Return the pytest failure lines for the audit text output (IMP-0086)."""
    lines = [line.rstrip() for line in (stdout or stderr).splitlines() if line.strip()]
    failed = [line for line in lines if line.startswith(("FAILED ", "ERROR "))]
    if failed:
        return failed[:max_lines]
    return lines[-max_lines:]


def _print_test_verification(test_res: dict[str, Any] | None) -> None:
    """Print the strict test verification result with a failure excerpt (IMP-0086)."""
    if test_res and test_res["passed"]:
        print("✅ Strict Test Verification PASS: Todos os testes passaram.")
        return
    print("❌ Strict Test Verification FAIL.")
    for line in _test_failure_excerpt(
        (test_res or {}).get("stdout", ""), (test_res or {}).get("stderr", "")
    ):
        print(f"   {line}")


def _print_contract_report(contract_report: Any) -> None:
    """Print the contract audit result, surfacing WARNs even when it passes (IMP-0088)."""
    if contract_report.passed:
        print("✅ Contract Audit PASS: contratos de governança íntegros.")
        for contract_warn in contract_report.violations:
            print(f" ⚠️ [{contract_warn.contract_id}] {contract_warn.detail}")
        return
    print("❌ Contract Audit FAIL: violações detectadas:")
    for contract_violation in contract_report.violations:
        print(
            f" - [{contract_violation.severity.value}] "
            f"{contract_violation.contract_id}: {contract_violation.detail}"
        )


def handle_audit(args: argparse.Namespace) -> int:
    target = Path(args.path).resolve()
    runner = QualityGateRunner(project_root=target)
    secret_res = runner.run_secret_scan()

    test_res: dict[str, Any] | None = None
    strict_passed = True
    if args.strict:
        run_kwargs: dict[str, Any] = {
            "timeout": resolve_test_timeout(default_timeout=DEFAULT_FULL_SUITE_TIMEOUT_SECONDS),
            "marker": getattr(args, "test_marker", None),
        }
        workers_val = getattr(args, "workers", None)
        if workers_val not in (None, ""):
            run_kwargs["workers"] = workers_val
        test_res = runner.run_tests(**run_kwargs)
        strict_passed = bool(test_res.get("passed", False))

    mutation_report = None
    if getattr(args, "mutation", False):
        engine = ASTMutationEngine(workspace_root=target)
        target_f: Path | None = None
        if getattr(args, "target_file", None):
            target_f = Path(args.target_file).resolve()
        else:
            for p in sorted(target.rglob("*.py")):
                if not any(
                    part.startswith(".") or part in ("venv", ".venv", "__pycache__", "tests")
                    for part in p.parts
                ):
                    target_f = p
                    break
        if target_f and target_f.exists():
            mutation_report = engine.run_mutation_testing(
                target_file=target_f, max_mutants=getattr(args, "max_mutants", 10)
            )

    wiring_res: dict[str, Any] | None = None
    if getattr(args, "wiring", False) or args.strict:
        wiring_res = runner.run_wiring_audit(strict_reachability=args.strict)
        if not wiring_res["passed"]:
            strict_passed = False

    reality_report = None
    if getattr(args, "reality", False):
        reality_report = RealityAuditEngine(workspace_root=target).run()
        if not reality_report.passed:
            strict_passed = False

    phase_report = None
    if getattr(args, "phases", False):
        phase_report = PhaseContractAuditor(workspace_root=target).run_full_probe()
        if not phase_report.passed:
            strict_passed = False

    structure_report = None
    if getattr(args, "structure", False):
        structure_report = StructuralBudgetAuditor(workspace_root=target).run()
        if not structure_report.passed:
            strict_passed = False

    contract_report = None
    if getattr(args, "contracts", False):
        contract_report = ContractEnforcer(workspace_root=target).audit(
            scope=getattr(args, "contracts_scope", "all"),
            commit_message=getattr(args, "contracts_message", None),
        )
        if not contract_report.passed:
            strict_passed = False

    overall_passed = bool(secret_res["passed"] and strict_passed)

    if args.format == "json":
        payload = {
            "passed": overall_passed,
            "secret_scan": secret_res,
            "findings": secret_res.get("findings", []),
            "strict_mode": args.strict,
            "test_verification": test_res,
            "wiring_audit": wiring_res,
            "reality_audit": reality_report.model_dump() if reality_report else None,
            "phase_contract": phase_report.model_dump() if phase_report else None,
            "structure_audit": structure_report.model_dump() if structure_report else None,
            "contract_audit": contract_report.model_dump() if contract_report else None,
            "mutation_report": mutation_report.model_dump() if mutation_report else None,
        }
        print(json.dumps(payload, indent=2))
    else:
        if secret_res["passed"]:
            print("✅ Pre-Flight Secret Scan PASS: Zero segredos detectados.")
        else:
            print("❌ Segredos encontrados:")
            for f in secret_res["findings"]:
                print(f" - {f['file']}:{f['line']} [{f['type']}]")

        if wiring_res:
            if wiring_res["passed"]:
                print("✅ Capability Auto-Wiring PASS: Todos os módulos conectados.")
            else:
                print("❌ Capability Auto-Wiring FAIL: Módulos desconectados detectados:")
                for unwired_mod in wiring_res.get("unwired_modules", []):
                    print(f" - {unwired_mod}")

        if args.strict:
            _print_test_verification(test_res)

        if reality_report:
            print(format_reality_report(reality_report))

        if phase_report:
            if phase_report.passed:
                print("✅ Phase Contract PASS: ordem das fases e pré-condições dos Gates íntegras.")
            else:
                print("❌ Phase Contract FAIL: violações detectadas:")
                for phase_violation in phase_report.violations:
                    print(
                        f" - [{phase_violation.rule_id}] {phase_violation.phase}: esperado "
                        f"{phase_violation.expected} | observado {phase_violation.observed}"
                    )

        if structure_report:
            if structure_report.passed:
                print("✅ Structural Budget PASS: nenhuma violação FAIL de orçamento estrutural.")
            else:
                print("❌ Structural Budget FAIL: violações detectadas:")
                for budget_violation in structure_report.violations:
                    print(
                        f" - [{budget_violation.severity.value}] {budget_violation.rule} "
                        f"{budget_violation.path}:{budget_violation.symbol} "
                        f"{budget_violation.measured}>{budget_violation.limit}"
                    )

        if contract_report:
            _print_contract_report(contract_report)

        if mutation_report:
            print("🧬 AST Mutation Testing:")
            print(f"  - Total de Mutantes: {mutation_report.total_mutants}")
            print(f"  - Mutantes Mortos (Killed): {mutation_report.killed}")
            print(f"  - Mutantes Sobreviventes: {mutation_report.survived}")
            print(f"  - Mutation Score: {mutation_report.mutation_score}%")
            for m in mutation_report.mutants:
                status_icon = "💀 KILLED" if m.status == "KILLED" else "⚠️ SURVIVED"
                print(f"    [{status_icon}] L{m.line_number}: {m.original_op} -> {m.mutated_op}")

    return 0 if overall_passed else 1


def handle_test_surgical(args: argparse.Namespace) -> int:
    from corporate_engineer.quality.surgical_runner import SurgicalTestRunner

    runner = SurgicalTestRunner(root_path=Path(args.workspace).resolve())
    extra_args = args.pytest_extra_args if getattr(args, "pytest_extra_args", None) else None
    report = runner.run(
        base_branch=args.base_branch,
        max_depth=args.depth,
        dry_run=args.dry_run,
        fallback_all=args.fallback_all,
        extra_args=extra_args,
    )

    if args.format == "json":
        output_str = report.model_dump_json(indent=2)
    else:
        lines = [
            "\n" + "=" * 60,
            "🔬 CORPORATE SURGICAL TDD RUNNER (IMP-0010)",
            "=" * 60,
            f"📌 Base Branch: {report.base_branch}",
            f"📂 Changed Files ({len(report.changed_files)}):",
        ]
        if report.changed_files:
            for f in report.changed_files:
                lines.append(f"   • {f}")
        else:
            lines.append("   (nenhum arquivo alterado detectado no Git diff / working tree)")

        lines.append(f"\n🎯 Affected Tests via Blast Radius ({len(report.affected_tests)}):")
        if report.affected_tests:
            for t in report.affected_tests:
                lines.append(f"   ⚡ {t}")
        else:
            lines.append("   (nenhum teste afetado detectado)")

        if report.command:
            lines.append(f"\n⚙️  Command: {report.command}")

        if report.executed:
            status_symbol = "✅ PASS" if report.passed else "❌ FAIL"
            lines.append(f"⏱️  Duration: {report.duration_ms:.2f} ms")
            lines.append(f"📊 Result: {status_symbol} (exit code: {report.exit_code})")
            if report.stdout:
                lines.append("\n--- Pytest Output ---")
                lines.append(report.stdout.strip())
            if report.stderr:
                lines.append("\n--- Pytest Stderr ---")
                lines.append(report.stderr.strip())
        elif report.affected_tests:
            lines.append("ℹ️  Dry-run mode: testes não executados.")

        lines.append("=" * 60 + "\n")
        output_str = "\n".join(lines)

    if args.output:
        out_p = Path(args.output).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(output_str, encoding="utf-8")
        print(f"✅ Relatório de teste cirúrgico salvo em: {out_p}")
    else:
        print(output_str)

    return report.exit_code if report.executed else 0


def handle_fix(args: argparse.Namespace) -> int:
    from corporate_engineer.eval.fixer import ASTSelfHealingFixer

    fixer = ASTSelfHealingFixer()
    target_path = Path(args.path).resolve()

    dry_run = not args.auto or args.dry_run

    if target_path.is_file():
        report = fixer.fix_file(target_path, dry_run=dry_run)
    else:
        report = fixer.fix_workspace(target_path, dry_run=dry_run)

    if args.format == "json":
        output_str = json.dumps(report.model_dump(), indent=2, ensure_ascii=False)
    else:
        status_mode = (
            "[DRY RUN - SEM ESCRITA]" if report.dry_run else "[AUTO FIX - MODIFICAÇÕES GRAVADAS]"
        )
        lines = [
            f"\n{'=' * 60}",
            "🛠️  AST Auto-Refactor & Self-Healing Fixer (IMP-0012)",
            f"{'=' * 60}",
            f"📁 Alvo               : {target_path}",
            f"⚙️  Modo               : {status_mode}",
            f"📊 Arquivos Analisados: {report.total_files_analyzed}",
            f"✏️  Arquivos Modificados: {report.files_modified}",
            f"🔧 Correções Aplicadas: {len(report.fixes_applied)}",
            f"🛡️  Risco Sistema 1    : {report.system_one_risk}",
            f"{'-' * 60}",
        ]
        if report.fixes_applied:
            lines.append("📋 Detalhes das Correções:")
            for fix in report.fixes_applied:
                lines.append(
                    f"   • [{fix.rule_name}] {fix.file_path}:{fix.line_number} - {fix.description}"
                )
        else:
            lines.append("✨ Nenhuma inconformidade estrutural detectada.")
        lines.append(f"{'=' * 60}\n")
        output_str = "\n".join(lines)

    if args.output:
        Path(args.output).write_text(output_str, encoding="utf-8")
        print(f"Relatório de correções salvo em: {args.output}")
    else:
        print(output_str)

    return 0


def handle_clean(args: argparse.Namespace) -> int:
    from corporate_engineer.quality.storage_cleaner import SafeStorageCleaner

    cleaner = SafeStorageCleaner()
    report = cleaner.clean_all(dry_run=args.dry_run)

    if args.format == "json":
        output_str = json.dumps(report.model_dump(), indent=2, ensure_ascii=False)
    else:
        status_mode = "[SIMULAÇÃO / DRY RUN]" if report.dry_run else "[LIMPEZA EXECUTADA]"
        lines = [
            f"\n{'=' * 60}",
            "🧹  Safe Storage Optimizer & Disk Hygiene Engine (ADR-014)",
            f"{'=' * 60}",
            f"⚙️  Modo               : {status_mode}",
            f"📊 Total Liberado     : {report.total_freed_gb} GB ({report.total_freed_bytes:,} bytes)",
            f"🎯 Alvos Processados  : {len(report.results)}",
            f"{'-' * 60}",
        ]
        for res in report.results:
            status_symbol = "✅" if res.success else "❌"
            error_msg = f" ({res.error})" if res.error else ""
            mb = round(res.freed_bytes / (1024**2), 2)
            lines.append(f"   {status_symbol} [{res.target_name}] {res.path} -> {mb} MB{error_msg}")
        lines.append(f"{'=' * 60}\n")
        output_str = "\n".join(lines)

    print(output_str)
    return 0


def handle_doctor(args: argparse.Namespace) -> int:
    """Execute EnvironmentDoctor probes and optional SAFE_LOCAL auto-remediation."""
    from corporate_engineer.quality.doctor import EnvironmentDoctor

    doctor = EnvironmentDoctor(workspace_root=Path(args.workspace).resolve())
    report = doctor.run(fix=bool(args.fix), use_cache=not bool(args.no_cache))

    if args.format == "json":
        output_str = report.model_dump_json(indent=2)
    elif args.format == "markdown":
        output_str = doctor.format_markdown(report)
    else:
        lines = [
            f"\n{'=' * 60}",
            f"🩺  ENVIRONMENT DOCTOR ({report.overall_status}) — IMP-0048",
            f"{'=' * 60}",
            f"📁 Workspace  : {report.workspace_root}",
            f"🔧 Auto-Fixed : {report.auto_fixed_count}",
            f"⏱️  Duration   : {report.duration_ms:.2f} ms",
            f"{'-' * 60}",
        ]
        for check in report.checks:
            lines.append(
                f"   • [{check.status.value}] {check.name} ({check.scope.value}): {check.detail}"
            )
        if report.pending_safe_fixes:
            lines.append("💡 Pending SAFE_LOCAL fixes:")
            lines.extend(f"   - {item}" for item in report.pending_safe_fixes)
        if report.pending_system_mutations:
            lines.append("⚠️ Pending SYSTEM_MUTATION actions:")
            lines.extend(f"   - {item}" for item in report.pending_system_mutations)
        lines.append(f"{'=' * 60}\n")
        output_str = "\n".join(lines)

    out_file = getattr(args, "output", None)
    if out_file:
        out_p = Path(out_file).resolve()
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(output_str, encoding="utf-8")
        if args.format != "json":
            print(f"✅ Relatório EnvironmentDoctor salvo em: {out_p}")
    else:
        print(output_str)

    return 1 if report.overall_status == "DEGRADED" else 0
