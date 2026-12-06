"""
Frontier Staff Advisor Engine (IMP-0059 / ADR-049).
Applies the `o-que-voce-faria` (Staff+ x PhD Frontier AI) decision protocol
automatically at Gate 1 and Gate 2 of the main Corp-Pipeline, anchored in AST,
Blast Radius, Adversarial Dialectic, and Pre-Flight audit evidence.
"""

from __future__ import annotations

import threading
from pathlib import Path
from typing import Any

from corporate_engineer.models import (
    AdversarialVerdict,
    GateAdvisoryReport,
    GatePhase,
    HumanGateAction,
    RedTeamVerdictStatus,
)
from corporate_engineer.rag.cached_ast_indexer import CachedASTCodebaseIndexer
from corporate_engineer.rag.impact import BlastRadiusAnalyzer

__all__ = ["FrontierStaffAdvisorEngine", "format_advisor_payload"]

_EPISTEMIC_LABELS: tuple[str, ...] = (
    "[PRIMEIROS PRINCÍPIOS]",
    "[EVIDÊNCIA CONDICIONADA]",
    "[ESTIMATIVA — VALIDAR EM BENCHMARK LOCAL]",
)


class FrontierStaffAdvisorEngine:
    """Automatic Staff+ x PhD advisory engine for Gate 1 and Gate 2."""

    def __init__(self, workspace_root: str | Path = ".") -> None:
        self.workspace_root = Path(workspace_root).resolve()
        self._lock = threading.RLock()

    def _collect_evidence(self, target_files: list[str] | None) -> tuple[list[str], int, list[str]]:
        """Resolve confined target files and gather AST/BlastRadius evidence safely."""
        if not target_files:
            return [], 0, []

        confined: list[str] = []
        downstream: set[str] = set()
        symbol_count = 0

        with self._lock:
            indexer = CachedASTCodebaseIndexer(root_path=self.workspace_root)
            analyzer = BlastRadiusAnalyzer(workspace_root=self.workspace_root)
            for raw_item in target_files:
                candidate = Path(raw_item)
                resolved = (
                    candidate.resolve()
                    if candidate.is_absolute()
                    else (self.workspace_root / candidate).resolve()
                )
                try:
                    rel_posix = resolved.relative_to(self.workspace_root).as_posix()
                except ValueError:
                    continue
                confined.append(rel_posix)
                if resolved.is_file() and resolved.suffix == ".py":
                    try:
                        parsed = indexer.index_file(resolved)
                        symbol_count += len(parsed)
                        blast = analyzer.analyze_file(rel_posix, max_depth=2)
                        downstream.update(
                            node.file_path
                            for node in blast.impacted_nodes
                            if node.file_path != rel_posix
                        )
                    except (OSError, SyntaxError, ValueError):
                        continue

        return confined, symbol_count, sorted(downstream)[:6]

    @staticmethod
    def _infer_agency_degree(topic: str, risk_level: str, file_count: int) -> int:
        """Select the lowest sufficient Agency Ladder step (0..4)."""
        lowered = topic.lower()
        if any(tok in lowered for tok in ("swarm", "enxame", "multi-agent", "parallel")):
            return 4 if "isol" in lowered or "swarm" in lowered else 3
        if any(
            tok in lowered
            for tok in ("pipeline", "gate", "implement", "refactor", "mcp", "orchestrat", "rag")
        ):
            return 3
        if any(tok in lowered for tok in ("schema", "pydantic", "extract", "prompt", "llm")):
            return 2
        if any(tok in lowered for tok in ("classify", "nli", "onnx", "router", "score", "eval")):
            return 1
        if risk_level.upper() in ("HIGH", "CRITICAL") or file_count > 1:
            return 3
        return 1

    def advise_gate_1(
        self,
        *,
        ticket_id: str,
        topic: str,
        risk_level: str = "MEDIUM",
        target_files: list[str] | None = None,
        adversarial_verdict: AdversarialVerdict | None = None,
        plan_text: str = "",
    ) -> GateAdvisoryReport:
        """Generate Gate 1 (post-REVERIFY, pre-TDD) o-que-voce-faria advisory."""
        evidence_files, symbol_count, downstream = self._collect_evidence(target_files)
        degree = self._infer_agency_degree(topic, risk_level, len(evidence_files))

        blocked_by_red_team = adversarial_verdict is not None and adversarial_verdict.status in (
            RedTeamVerdictStatus.HARDEN_REQUIRED,
            RedTeamVerdictStatus.REJECTED,
        )
        recommended = HumanGateAction.DENY if blocked_by_red_team else HumanGateAction.CONFIRM

        downstream_note = (
            f"Blast radius downstream: {', '.join(downstream)}."
            if downstream
            else "Blast radius confinado aos arquivos-alvo declarados."
        )
        verdict_note = (
            f"Dialectic={adversarial_verdict.status.value} "
            f"(chaos={len(adversarial_verdict.chaos_matrix)})."
            if adversarial_verdict is not None
            else "Dialectic pendente ou fast-path."
        )

        physics = (
            f"[PRIMEIROS PRINCÍPIOS] Risco={risk_level.upper()}; "
            f"símbolos AST analisados={symbol_count}; {verdict_note} {downstream_note}"
        )
        boring_tech = (
            f"Degrau 0/1 (AST + contratos _FrozenDTO + regras determinísticas) absorve validação "
            f"estrutural e segurança antes de acionar Degrau {degree}."
        )
        decision = (
            f"Eu {'BLOQUEARIA o avanço' if blocked_by_red_team else 'EXECUTARIA em t0'} no Degrau "
            f"{degree} para '{ticket_id}': contratos imutáveis primeiro, Shift-Left TDD RED->GREEN "
            f"e isolamento estrito sem multi-agente especulativo. Não construiria pipelines pesados "
            f"ou fine-tuning antes de estabilizar o eval."
        )
        if plan_text.strip():
            decision = f"{decision} Escopo ancorado no plano ({len(plan_text)} chars)."

        pareto = (
            f"Degrau {degree} com verificador determinístico domina baseline manual em cobertura e "
            f"domina enxames multi-agente em latência P99, custo e erro composto p^n "
            f"[ESTIMATIVA — VALIDAR EM BENCHMARK LOCAL]."
        )
        triggers = [
            "Se taxa de falha nos testes de contrato ou Chaos Matrix > 0% -> bloquear e corrigir antes do Gate 2.",
            "Se recall de recuperação AST/léxica < 75% em amostras reais -> promover para índice híbrido.",
        ]
        eval_plan = (
            "TDD RED->GREEN com matriz de caos (fail-closed em erro de gate, concorrência com RLock, "
            "bloqueio de path traversal) e rollback via git revert/branch isolada."
        )
        prompt_summary = (
            f"[GATE 1 | Recomendação: {recommended.value}] Confirmar avanço para TDD (`sim`/`proceed`), "
            f"negar (`não`) ou enviar outro prompt?"
        )

        return GateAdvisoryReport(
            gate_phase=GatePhase.GATE_1,
            ticket_id=ticket_id,
            agency_degree=degree,
            recommended_action=recommended,
            physics_and_invariants=physics,
            boring_tech_check=boring_tech,
            decision_t0=decision,
            pareto_summary=pareto,
            falsification_triggers=triggers,
            eval_and_redteam_plan=eval_plan,
            epistemic_labels=list(_EPISTEMIC_LABELS),
            evidence_files=evidence_files,
            human_prompt_summary=prompt_summary,
        )

    def advise_gate_2(
        self,
        *,
        ticket_id: str,
        topic: str,
        audit_passed: bool,
        risk_level: str = "MEDIUM",
        target_files: list[str] | None = None,
        test_summary: str = "",
        secret_scan_passed: bool = True,
        wiring_passed: bool = True,
        code_changes_count: int = 0,
    ) -> GateAdvisoryReport:
        """Generate Gate 2 (post-AUDIT, pre-DELIVER) o-que-voce-faria advisory."""
        evidence_files, symbol_count, downstream = self._collect_evidence(target_files)
        degree = self._infer_agency_degree(topic, risk_level, len(evidence_files))

        all_clear = audit_passed and secret_scan_passed and wiring_passed
        recommended = HumanGateAction.CONFIRM if all_clear else HumanGateAction.DENY

        physics = (
            f"[EVIDÊNCIA CONDICIONADA] Gate 2 ({ticket_id}): audit_passed={audit_passed}, "
            f"secret_scan={secret_scan_passed}, wiring={wiring_passed}, diffs={code_changes_count}, "
            f"símbolos={symbol_count}. {test_summary or 'Verificação Pre-Flight avaliada.'}"
        )
        boring_tech = (
            "Oráculo determinístico completo (pytest + ruff + mypy + secret_scanner + audit --wiring) "
            "substitui qualquer auto-aprovação subjetiva de LLM."
        )
        decision = (
            f"Eu {'LIBERARIA a entrega (branch + push + PR)' if all_clear else 'BLOQUEARIA a entrega (NEGAR push/PR)'} "
            f"para '{ticket_id}': todos os invariantes de segurança e auto-wiring "
            f"{'estão verdes' if all_clear else 'apresentam pendência bloqueante'}. "
            f"Não faria merge direto na main nem pularia push pré-PR."
        )
        pareto = (
            f"Entrega via PR em branch isolada com Pre-Flight verde (2-way door, rollback imediato) "
            f"supera entrega direta ou auto-merge sem gate humano. Downstream: "
            f"{', '.join(downstream) if downstream else 'nenhum arquivo adicional'}."
        )
        triggers = [
            "Se qualquer checagem do Pre-Flight ou regressão falhar -> manter DENY até correção.",
            "Se surgir regressão pós-merge -> reverter commit do PR sem perda de estado.",
        ]
        eval_plan = "Pre-Flight 100% verde + push remoto obrigatório antes da URL de PR + atualização de state.md."
        prompt_summary = (
            f"[GATE 2 | Recomendação: {recommended.value}] Confirmar entrega/PR (`sim`/`proceed`), "
            f"negar (`não`) ou enviar outro prompt?"
        )

        return GateAdvisoryReport(
            gate_phase=GatePhase.GATE_2,
            ticket_id=ticket_id,
            agency_degree=degree,
            recommended_action=recommended,
            physics_and_invariants=physics,
            boring_tech_check=boring_tech,
            decision_t0=decision,
            pareto_summary=pareto,
            falsification_triggers=triggers,
            eval_and_redteam_plan=eval_plan,
            epistemic_labels=list(_EPISTEMIC_LABELS),
            evidence_files=evidence_files,
            human_prompt_summary=prompt_summary,
        )

    @staticmethod
    def format_compact_hook_tag(report: GateAdvisoryReport) -> str:
        """Format a compact single-token tag for PreInvocation Turn 1 (<=300 chars total)."""
        return f"ADV:D{report.agency_degree}/{report.recommended_action.value}"

    @staticmethod
    def format_markdown(report: GateAdvisoryReport) -> str:
        """Render GateAdvisoryReport as structured markdown for Gate 1 or Gate 2."""
        triggers_md = "\n".join(f"  - {item}" for item in report.falsification_triggers)
        files_md = ", ".join(f"`{f}`" for f in report.evidence_files) or "`workspace`"
        return "\n".join(
            [
                f"### 🧭 Parecer `frontier-staff-advisor` ({report.gate_phase.value} | Degrau {report.agency_degree} | Recomendação: `{report.recommended_action.value}`)",
                f"- **Arquivos analisados**: {files_md}",
                f"- **1. Física & Invariantes**: {report.physics_and_invariants}",
                f"- **2. Tecnologia Entediante (Degrau 0/1)**: {report.boring_tech_check}",
                f"- **3. Decisão t0**: {report.decision_t0}",
                f"- **4. Fronteira de Pareto**: {report.pareto_summary}",
                "- **5. Critérios de Falsificação**:",
                triggers_md,
                f"- **6. Eval, Red Team & Rollback**: {report.eval_and_redteam_plan}",
                f"- **Ação para o Humano**: {report.human_prompt_summary}",
            ]
        )


def format_advisor_payload(report: GateAdvisoryReport) -> dict[str, Any]:
    """Serialize GateAdvisoryReport into a clean JSON-compatible dictionary."""
    return report.model_dump()
