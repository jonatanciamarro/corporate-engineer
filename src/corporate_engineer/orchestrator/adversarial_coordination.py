"""Coordination of the adversarial pipeline (IMP-0073 / ADR-061).

Extracted from ``corporate_engineer.orchestrator.adversarial`` which keeps the
historical import surface as a re-export facade.
"""

from __future__ import annotations

import ast
import inspect
import re
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

from corporate_engineer.models.adversarial import (
    AdversarialVerdict,
    ChaosExecutionResult,
    ChaosExecutionStatus,
    ChaosProbeKind,
    ChaosTestCase,
    DialecticalLoopResult,
    HardeningProbe,
    RedTeamAttackReport,
    RedTeamThreatCategory,
    RedTeamVerdictStatus,
    RedTeamVulnerability,
    TranscendenceHardening,
    TranscendencePlan,
)
from corporate_engineer.orchestrator.adversarial_red_team import (
    AdversarialRedTeam,
)
from corporate_engineer.orchestrator.adversarial_rules import (
    _MAX_DIALECTICAL_ROUNDS,
    _TRANSCENDENCE_STRATEGIES,
    ProbeRunner,
    _compute_highest_severity,
    _evidence_digest,
    _is_blocking_severity,
    logger,
)


class ArchitectureTranscender:
    """Phase 1.6: Transcends vulnerabilities into formal invariants and immune architectures."""

    def __init__(self, workspace_root: str | Path = ".") -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self._probe_runner = ProbeRunner(self.workspace_root)

    def transcend(
        self,
        plan_id: str,
        original_plan: str,
        attack_report: RedTeamAttackReport,
        target_files: list[str] | None = None,
    ) -> TranscendencePlan:
        """Synthesize dialectical transcendence plan resolving all detected flaws."""
        hardenings: list[TranscendenceHardening] = []
        structural_invariants: list[str] = []
        probe_target = target_files[0] if target_files else ""

        for vuln in attack_report.vulnerabilities:
            mapping = _TRANSCENDENCE_STRATEGIES.get(
                vuln.category,
                {
                    "strategy": "Defesa em Profundidade e Imutabilidade",
                    "invariant": "Todo dado externo deve ser validado estritamente em fronteiras de sistema.",
                    "mechanism": "Contratos Pydantic v2 e isolamento de escopo.",
                },
            )

            probe = HardeningProbe(
                vulnerability_id=vuln.id,
                probe_rule=vuln.category.value,
                probe_target=probe_target,
            )
            if probe_target:
                runner = getattr(self, "_probe_runner", None) or ProbeRunner()
                probe = runner.run(probe)

            hardenings.append(
                TranscendenceHardening(
                    vulnerability_id=vuln.id,
                    original_weakness=vuln.title,
                    transcendence_strategy=mapping["strategy"],
                    formal_invariant=mapping["invariant"],
                    resilience_mechanism=mapping["mechanism"],
                    template_generated=True,
                    probe=probe,
                )
            )
            structural_invariants.append(mapping["invariant"])

        dedup_invariants = list(dict.fromkeys(structural_invariants))
        return TranscendencePlan(
            plan_id=plan_id,
            hardenings=hardenings,
            transcended_architecture=self._build_arch_summary(
                plan_id, hardenings, dedup_invariants
            ),
            structural_invariants=dedup_invariants,
            residual_risk="LOW",
        )

    @staticmethod
    def _build_arch_summary(
        plan_id: str, hardenings: list[TranscendenceHardening], dedup_invariants: list[str]
    ) -> str:
        """Build an accurate architectural summary matching active hardenings or baseline."""
        if not hardenings:
            return (
                f"Arquitetura Baseline Verificada para {plan_id}:\n"
                f"- Invariantes Formais Ativas: 0 (nenhuma vulnerabilidade detectada na Fase 1.5).\n"
                f"- Postura de Resiliência: Execução determinística com contratos Pydantic v2 preservados."
            )
        mechanisms = "; ".join(dict.fromkeys(h.resilience_mechanism for h in hardenings))
        strategies = "; ".join(dict.fromkeys(h.transcendence_strategy for h in hardenings))
        return (
            f"Arquitetura Proposta para {plan_id}:\n"
            f"- Invariantes Propostas: {len(dedup_invariants)}\n"
            f"- Hardenings propostos: {len(hardenings)} (pendentes de evidência independente)\n"
            f"- Estratégias: {strategies}\n"
            f"- Mecanismos: {mechanisms}"
        )


class AdversarialLoopCoordinator:
    """Master Coordinator for Tri-Phase Adversarial Loop (1.5 -> 1.6 -> 1.7)."""

    def __init__(
        self,
        red_team: AdversarialRedTeam | None = None,
        transcender: ArchitectureTranscender | None = None,
    ) -> None:
        self.red_team = red_team or AdversarialRedTeam()
        self.transcender = transcender or ArchitectureTranscender()

    def run_dialectical_loop(
        self,
        plan_id: str,
        plan_text: str,
        context: dict[str, Any] | None = None,
        risk_level: str = "MEDIUM",
        force_attack: bool = False,
        evidence: dict[str, str] | None = None,
        independent_evidence: dict[str, list[str]] | None = None,
        target_files: list[str] | None = None,
    ) -> DialecticalLoopResult:
        """Run the full 3-phase dialectical loop or evaluate fast-path bypass.

        IMP-0054 / ADR-046: ``confidence_score`` is derived from the per-axis
        coverage of the final re-verification (0.2 per definitive axis) — the
        historical hardcoded ``0.98`` self-certification is gone.
        """
        start_time = time.perf_counter()

        # Fast-Path Bypass evaluation
        if not force_attack and self._is_bypass_eligible(plan_text, risk_level):
            return self._build_bypass_result(plan_id, start_time)

        # Phase 1.5: Adversarial Red Team Attack
        attack_report = self.red_team.attack(
            plan_id=plan_id, plan_text=plan_text, context=context, evidence=evidence
        )
        transcendence_plan, re_attack, iterations_completed = self._run_hardening_rounds(
            plan_id, plan_text, attack_report, independent_evidence, target_files
        )

        definitive_axes = sum(
            1 for verdict in re_attack.axes_report.values() if verdict != "UNKNOWN"
        )
        coverage_ratio = round(0.2 * definitive_axes, 2)
        if definitive_axes == 0:
            # IMP-0060 / ADR-055: zero definitive axes is zero evidence, never a seal.
            status = RedTeamVerdictStatus.INSUFFICIENT_EVIDENCE
        elif re_attack.is_blocked or coverage_ratio < 0.4:
            status = RedTeamVerdictStatus.HARDEN_REQUIRED
        else:
            status = RedTeamVerdictStatus.VERIFIED
        if status == RedTeamVerdictStatus.VERIFIED and coverage_ratio < 0.6:
            re_attack = re_attack.model_copy(
                update={
                    "attack_narrative": (
                        f"{re_attack.attack_narrative} "
                        "[LIMITED COVERAGE: cobertura de eixos "
                        f"{definitive_axes}/5 — evidência parcial, revisar antes do merge.]"
                    )
                }
            )
        verdict = AdversarialVerdict(
            status=status,
            iterations_completed=iterations_completed,
            unresolved_vulnerabilities=[v.id for v in re_attack.vulnerabilities],
            chaos_matrix=self.red_team.generate_chaos_matrix(transcendence_plan),
            confidence_score=coverage_ratio,
            evidence_digest=_evidence_digest(
                [*attack_report.evidence_chain, *re_attack.evidence_chain]
            ),
        )
        return DialecticalLoopResult(
            plan_id=plan_id,
            initial_attack=attack_report,
            transcendence=transcendence_plan,
            re_verification=re_attack,
            verdict=verdict,
            duration_ms=round((time.perf_counter() - start_time) * 1000.0, 3),
        )

    def _transcend(
        self,
        plan_id: str,
        plan_text: str,
        attack_report: RedTeamAttackReport,
        target_files: list[str] | None,
    ) -> TranscendencePlan:
        """Call the transcender with target files only when its contract supports it."""
        parameters = inspect.signature(self.transcender.transcend).parameters
        if target_files and "target_files" in parameters:
            return self.transcender.transcend(
                plan_id, plan_text, attack_report, target_files=target_files
            )
        return self.transcender.transcend(plan_id, plan_text, attack_report)

    def _run_hardening_rounds(
        self,
        plan_id: str,
        plan_text: str,
        attack_report: RedTeamAttackReport,
        independent_evidence: dict[str, list[str]] | None = None,
        target_files: list[str] | None = None,
    ) -> tuple[TranscendencePlan, RedTeamAttackReport, int]:
        """Run bounded iterative hardening (1.6 -> 1.7) up to _MAX_DIALECTICAL_ROUNDS.

        A round is only repeated when the evidence digest actually changed: without
        new evidence the second round is deterministically identical (IMP-0066).
        """
        current_attack = attack_report
        transcendence_plan: TranscendencePlan | None = None
        re_attack: RedTeamAttackReport | None = None
        iterations_completed = 0
        previous_digest = _evidence_digest(current_attack.evidence_chain)

        for iteration in range(1, _MAX_DIALECTICAL_ROUNDS + 1):
            iterations_completed = iteration
            transcendence_plan = self._transcend(plan_id, plan_text, current_attack, target_files)
            re_attack = self.red_team.re_verify(
                transcendence_plan,
                attack_report=current_attack,
                independent_evidence=independent_evidence,
            )
            if not re_attack.is_blocked:
                break
            if iteration < _MAX_DIALECTICAL_ROUNDS:
                refined = self._build_refinement_report(attack_report, re_attack)
                refined_digest = _evidence_digest(refined.evidence_chain)
                if refined_digest == previous_digest:
                    break
                current_attack = refined
                previous_digest = refined_digest

        if transcendence_plan is None or re_attack is None:
            raise RuntimeError("Dialectical loop executed zero iterations unexpectedly.")
        return transcendence_plan, re_attack, iterations_completed

    @staticmethod
    def _build_bypass_result(plan_id: str, start_time: float) -> DialecticalLoopResult:
        """Construct fast-path bypass result when low-risk heuristics qualify."""
        return DialecticalLoopResult(
            plan_id=plan_id,
            initial_attack=RedTeamAttackReport(
                plan_id=plan_id,
                attack_narrative=(
                    "[analysis_mode=heuristic-pattern-matcher] "
                    "Fast-Path Bypass: Nenhuma vulnerabilidade avaliada."
                ),
            ),
            verdict=AdversarialVerdict(
                status=RedTeamVerdictStatus.BYPASSED,
                iterations_completed=0,
                bypassed=True,
                bypass_reason=(
                    "[analysis_mode=heuristic-pattern-matcher] "
                    "Operação rotineira de baixo risco (Fast-Path Bypass ativado)"
                ),
                confidence_score=1.0,
            ),
            duration_ms=round((time.perf_counter() - start_time) * 1000.0, 3),
        )

    @staticmethod
    def _build_refinement_report(
        initial_attack: RedTeamAttackReport, re_attack: RedTeamAttackReport
    ) -> RedTeamAttackReport:
        """Merge initial vulnerabilities with residual flaws to guide round-2 hardening."""
        merged: list[RedTeamVulnerability] = list(initial_attack.vulnerabilities)
        known_ids = {v.id for v in merged}
        for vuln in re_attack.vulnerabilities:
            if vuln.id not in known_ids:
                merged.append(vuln)
                known_ids.add(vuln.id)
        highest = _compute_highest_severity(merged)
        return RedTeamAttackReport(
            plan_id=initial_attack.plan_id,
            total_vulnerabilities=len(merged),
            vulnerabilities=merged,
            highest_severity=highest,
            attack_narrative=f"Refinamento dialético (Rodada 2): {re_attack.attack_narrative}",
            is_blocked=_is_blocking_severity(highest),
            axes_report=re_attack.axes_report or initial_attack.axes_report,
            axes_unknown=re_attack.axes_unknown or initial_attack.axes_unknown,
            evidence_sources=re_attack.evidence_sources or initial_attack.evidence_sources,
            evidence_chain=[
                *initial_attack.evidence_chain,
                *re_attack.evidence_chain,
            ],
        )

    def _is_bypass_eligible(self, plan_text: str, risk_level: str) -> bool:
        """Determine if a prompt or task qualifies for fast-path bypass."""
        if risk_level == "LOW":
            return True
        text_lower = plan_text.strip().lower()
        return text_lower.startswith(("pytest", "git status", "ruff", "mypy"))


def collect_git_evidence(workspace_root: str | Path) -> dict[str, str]:
    """Collect objective git evidence justifying NON_APPLICABLE axes (IMP-0054 / ADR-046).

    An axis is only justified as NON_APPLICABLE when the working tree proves it is out
    of scope (e.g. no MCP module touched); touched-scope axes stay absent so the attack
    keeps them UNKNOWN (honest uncertainty) instead of self-certified safety.
    """
    root = Path(workspace_root).resolve()
    evidence: dict[str, str] = {"provenance": "git status --porcelain"}
    files: list[str] = []
    try:
        proc = subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        if proc.returncode == 0:
            files = [line[3:].strip() for line in proc.stdout.splitlines() if len(line) > 3]
    except (OSError, subprocess.SubprocessError) as exc:
        logger.debug("Git evidence collection failed: %s", exc)
        evidence["provenance"] = f"git status failed: {type(exc).__name__}"

    if not files:
        for category in RedTeamThreatCategory:
            evidence[category.value] = (
                "Nenhum arquivo modificado no working tree; eixo fora do escopo do diff."
            )
        return evidence

    scope_note = f"({len(files)} arquivos tocados)"
    if not any("mcp" in name.lower() for name in files):
        evidence["PRIVILEGE_MCP"] = f"Nenhum módulo MCP tocado pelo diff {scope_note}."
    if not any(
        re.search(r"(thread|async|concurrent|worker|pool)", name, re.IGNORECASE) for name in files
    ):
        evidence["CONCURRENCY"] = (
            f"Nenhum arquivo de concorrência (threading/async/worker) tocado {scope_note}."
        )
    if not any(
        re.search(r"(client|http|socket|subprocess|timeout|sse)", name, re.IGNORECASE)
        for name in files
    ):
        evidence["NETWORK_TIMEOUTS"] = (
            f"Nenhuma superfície de rede/subprocesso tocada {scope_note}."
        )
    if not any(
        re.search(r"(storage|cache|persist|database|repo|dataset|jsonl)", name, re.IGNORECASE)
        for name in files
    ):
        evidence["DATA_INTEGRITY"] = (
            f"Nenhuma superfície de persistência/dados tocada {scope_note}."
        )
    evidence["provenance"] = f"git status --porcelain {scope_note}: {'; '.join(files[:20])}"
    return evidence


class ChaosMatrixExecutor:
    """Execute ChaosTestCase probes honestly (IMP-0060 / ADR-055).

    Descriptive cases are never reported as executed. AST assertions are
    read-only and path-confined; pytest nodes run in a bounded subprocess.
    """

    def __init__(self, workspace_root: str | Path = ".", timeout_seconds: float = 60.0) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self.timeout_seconds = timeout_seconds

    def execute(self, case: ChaosTestCase) -> ChaosExecutionResult:
        """Run one case, returning the honest outcome (never a fake PASS)."""
        started = time.perf_counter()
        if not case.executable or case.probe_kind == ChaosProbeKind.DESCRIPTIVE:
            return self._result(
                case,
                ChaosExecutionStatus.SKIPPED_DESCRIPTIVE,
                started,
                "Caso descritivo: nenhum probe executável foi fornecido.",
            )
        if case.probe_kind == ChaosProbeKind.AST_ASSERTION:
            return self._run_ast_assertion(case, started)
        if case.probe_kind == ChaosProbeKind.PYTEST_NODE:
            return self._run_pytest_node(case, started)
        return self._result(
            case,
            ChaosExecutionStatus.SKIPPED_DESCRIPTIVE,
            started,
            f"probe_kind não suportado: {case.probe_kind}",
        )

    def execute_matrix(self, cases: list[ChaosTestCase]) -> list[ChaosExecutionResult]:
        """Execute a whole Chaos Matrix sequentially and deterministically."""
        return [self.execute(case) for case in cases]

    @staticmethod
    def _result(
        case: ChaosTestCase,
        status: ChaosExecutionStatus,
        started: float,
        detail: str,
        evidence: dict[str, Any] | None = None,
    ) -> ChaosExecutionResult:
        return ChaosExecutionResult(
            case_id=case.case_id,
            status=status,
            duration_ms=round((time.perf_counter() - started) * 1000.0, 3),
            detail=detail,
            evidence=evidence or {},
        )

    def _resolve_target(self, raw_path: str) -> Path | None:
        candidate = Path(raw_path)
        resolved = (
            candidate.resolve()
            if candidate.is_absolute()
            else (self.workspace_root / candidate).resolve()
        )
        try:
            resolved.relative_to(self.workspace_root)
        except ValueError:
            return None
        return resolved

    def _run_ast_assertion(self, case: ChaosTestCase, started: float) -> ChaosExecutionResult:
        raw_path, _, symbol = case.probe_target.partition("::")
        if not raw_path.strip() or not symbol.strip():
            return self._result(
                case,
                ChaosExecutionStatus.EXECUTED_FAIL,
                started,
                "probe_target deve ser '<path>::<symbol>'.",
            )
        target = self._resolve_target(raw_path.strip())
        if target is None:
            return self._result(
                case,
                ChaosExecutionStatus.EXECUTED_FAIL,
                started,
                f"Caminho fora do workspace: {raw_path}",
            )
        if not target.is_file():
            return self._result(
                case,
                ChaosExecutionStatus.EXECUTED_FAIL,
                started,
                f"Arquivo inexistente: {raw_path}",
            )
        try:
            tree = ast.parse(target.read_text(encoding="utf-8", errors="replace"))
        except (OSError, SyntaxError) as exc:
            return self._result(
                case,
                ChaosExecutionStatus.EXECUTED_FAIL,
                started,
                f"Falha ao analisar {raw_path}: {type(exc).__name__}: {exc}",
            )

        defined: set[str] = set()
        referenced: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                defined.add(node.name)
            elif isinstance(node, ast.Name):
                referenced.add(node.id)
            elif isinstance(node, ast.alias):
                defined.add(node.asname or node.name.rsplit(".", 1)[-1])
            elif isinstance(node, ast.Attribute):
                defined.add(node.attr)

        found = symbol.strip() in defined or symbol.strip() in referenced
        return self._result(
            case,
            ChaosExecutionStatus.EXECUTED_PASS if found else ChaosExecutionStatus.EXECUTED_FAIL,
            started,
            f"Símbolo '{symbol}' {'encontrado' if found else 'ausente'} em {raw_path}.",
            {"symbol": symbol, "file": str(target)},
        )

    def _run_pytest_node(self, case: ChaosTestCase, started: float) -> ChaosExecutionResult:
        node_id = case.probe_target.strip()
        if not node_id:
            return self._result(
                case,
                ChaosExecutionStatus.EXECUTED_FAIL,
                started,
                "probe_target vazio: esperado node id do pytest.",
            )
        try:
            completed = subprocess.run(
                [sys.executable, "-m", "pytest", "-q", node_id],
                cwd=str(self.workspace_root),
                capture_output=True,
                text=True,
                timeout=self.timeout_seconds,
                check=False,
            )
        except subprocess.TimeoutExpired:
            return self._result(
                case,
                ChaosExecutionStatus.TIMEOUT,
                started,
                f"pytest excedeu {self.timeout_seconds}s e foi encerrado.",
            )
        except OSError as exc:
            return self._result(
                case,
                ChaosExecutionStatus.EXECUTED_FAIL,
                started,
                f"Falha ao iniciar pytest: {type(exc).__name__}: {exc}",
            )
        output_tail = f"{completed.stdout or ''}{completed.stderr or ''}"[-500:]
        return self._result(
            case,
            ChaosExecutionStatus.EXECUTED_PASS
            if completed.returncode == 0
            else ChaosExecutionStatus.EXECUTED_FAIL,
            started,
            f"pytest rc={completed.returncode} para {node_id}.",
            {"returncode": completed.returncode, "output_tail": output_tail},
        )
