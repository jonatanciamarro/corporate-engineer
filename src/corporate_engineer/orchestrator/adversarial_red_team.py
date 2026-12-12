"""Red team of the adversarial pipeline (IMP-0073 / ADR-061).

Extracted from ``corporate_engineer.orchestrator.adversarial`` which keeps the
historical import surface as a re-export facade.
"""

from __future__ import annotations

import re
import threading
from typing import Any

from corporate_engineer.models.adversarial import (
    AdversarialEvidenceKind,
    ChaosTestCase,
    EvidenceRecord,
    EvidenceRecordKind,
    ProbeOutcome,
    RedTeamAttackReport,
    RedTeamThreatCategory,
    RedTeamVulnerability,
    RedTeamVulnerabilitySeverity,
    TranscendenceHardening,
    TranscendencePlan,
)
from corporate_engineer.orchestrator.adversarial_rules import (
    _BENIGN_TOPIC_PATTERNS,
    _THREAT_RULES,
    _analyze_plan_ast,
    _compute_highest_severity,
    _digest_text,
    _has_mitigation_signal,
    _infer_category_from_text,
    _is_blocking_severity,
    _is_placeholder_or_empty,
    _patterns_for,
    _ReVerifyContext,
    _validate_hardening,
    logger,
)
from corporate_engineer.telemetry.fallback import emit_fallback_event


class AdversarialRedTeam:
    """Phase 1.5 and Phase 1.7: Attacks plans and re-verifies transcended architectures.

    IMP-0054 / ADR-046: every threat axis always receives a finite verdict
    (VULNERABLE / MITIGATED / NON_APPLICABLE / UNKNOWN) and confidence is derived
    from axis coverage — the historical fixed ``0.98`` self-certification is gone.
    """

    # Defaults at class level keep subclasses that bypass __init__() (test doubles,
    # injected collaborators) working without the Wave 2 semantic-judge attributes.
    router: Any | None = None
    enable_semantic_judge: bool = True
    judge_engine: Any | None = None

    def __init__(
        self,
        router: Any | None = None,
        enable_semantic_judge: bool | None = None,
        judge_engine: Any | None = None,
    ) -> None:
        self.router = router
        self.judge_engine = judge_engine
        # IMP-0060 / ADR-055: the judge is on by default; absence of an engine is
        # an explicit, observable fallback instead of a silent heuristic-only run.
        self.enable_semantic_judge = (
            True if enable_semantic_judge is None else enable_semantic_judge
        )
        self._lock = threading.RLock()
        self._judge_fallback_emitted = False

    _fallback_lock: threading.RLock = threading.RLock()

    def _emit_judge_fallback(self, reason: str) -> None:
        """Emit at most one structured fallback event per engine instance."""
        with self._fallback_lock:
            if getattr(self, "_judge_fallback_emitted", False):
                return
            self._judge_fallback_emitted = True
        emit_fallback_event(
            component="adversarial.semantic_judge",
            primary="onnx-nli",
            fallback="heuristic-pattern-matcher",
            reason=reason,
        )

    @staticmethod
    def _rule_for_category(category: RedTeamThreatCategory) -> dict[str, Any] | None:
        """Return the heuristic threat rule for a mandatory axis, if defined."""
        for rule in _THREAT_RULES:
            if rule["category"] == category:
                return rule
        return None

    def _judge_axis(
        self, plan_text: str, rule: dict[str, Any], combined_text: str
    ) -> tuple[str, list[str]]:
        """Decide VULNERABLE vs MITIGATED for a matched axis; return (verdict, sources)."""
        sources: list[str] = []
        if self.judge_engine is not None:
            try:
                judgment = self.judge_engine.decide_noul(
                    state=f"CATEGORIA: {rule['category'].value}\nPLANO:\n{plan_text[:1200]}",
                    hypothesis=(
                        f"A vulnerabilidade '{rule['title']}' ({rule['category'].value}) "
                        "permanece sem mitigação real no plano."
                    ),
                    instructions="Avalie se o texto descreve risco real não mitigado (True) ou controle já aplicado (False).",
                )
                if not judgment.decision and judgment.probability >= 0.7:
                    return "MITIGATED", [f"judge_engine={judgment.engine_name}"]
            except (RuntimeError, ValueError, TypeError, OSError, AttributeError) as exc:
                logger.debug("Independent judge fallback to VULNERABLE: %s", exc)
            return "VULNERABLE", sources
        if self.enable_semantic_judge:
            if self.router is not None:
                try:
                    judge = self.router.judge_red_team_finding(
                        plan_text=plan_text,
                        category=rule["category"].value,
                        title=rule["title"],
                    )
                    if not judge.decision:
                        return "MITIGATED", [f"router_judge={judge.engine_name}"]
                except (RuntimeError, ValueError, TypeError, OSError, AttributeError) as exc:
                    logger.debug("Semantic Red Team judge fallback: %s", exc)
                    self._emit_judge_fallback(f"judge error: {exc}")
            else:
                self._emit_judge_fallback(
                    "semantic judge enabled by default but no router/judge_engine was injected"
                )
        return "VULNERABLE", sources

    def attack(
        self,
        plan_id: str,
        plan_text: str,
        context: dict[str, Any] | None = None,
        evidence: dict[str, str] | None = None,
    ) -> RedTeamAttackReport:
        """Execute Phase 1.5 adversarial attack with mandatory per-axis verdicts."""
        vulnerabilities: list[RedTeamVulnerability] = []
        combined_text = plan_text.lower() + (f" {str(context).lower()}" if context else "")
        evidence = evidence or {}
        axes_report: dict[str, str] = {}
        axes_unknown: list[str] = []
        evidence_sources: list[str] = []
        evidence_chain: list[EvidenceRecord] = []
        ast_findings = _analyze_plan_ast(plan_text)
        ast_by_category: dict[RedTeamThreatCategory, list[str]] = {}
        for finding in ast_findings:
            ast_by_category.setdefault(finding.category, []).append(finding.detail)

        for category in RedTeamThreatCategory:
            rule = self._rule_for_category(category)
            ast_hits = ast_by_category.get(category, [])
            if ast_hits and rule is not None:
                # Structural evidence is a hard oracle: never downgraded by an NLI judge.
                vulnerabilities.append(
                    RedTeamVulnerability(
                        id=f"VULN-{len(vulnerabilities) + 1:03d}",
                        category=rule["category"],
                        severity=rule["severity"],
                        title=rule["title"],
                        description="; ".join(ast_hits),
                        attack_vector=rule["attack_vector"],
                        target_component=rule["target_component"],
                        evidence_kind=AdversarialEvidenceKind.AST_STRUCTURAL,
                        evidence_detail="; ".join(ast_hits),
                    )
                )
                evidence_sources.append(f"{category.value}: AST structural evidence")
                evidence_detail = "; ".join(ast_hits)
                evidence_chain.append(
                    EvidenceRecord(
                        kind=EvidenceRecordKind.AST,
                        source=f"attack:{category.value}",
                        detail=evidence_detail,
                        digest=_digest_text(evidence_detail),
                    )
                )
                axes_report[category.value] = "VULNERABLE"
                continue

            matched = rule is not None and any(
                re.search(pattern, combined_text) for pattern in _patterns_for(rule)
            )
            if matched and rule is not None:
                verdict, judge_sources = self._judge_axis(plan_text, rule, combined_text)
                evidence_sources.extend(judge_sources)
                if verdict == "VULNERABLE":
                    vulnerabilities.append(
                        RedTeamVulnerability(
                            id=f"VULN-{len(vulnerabilities) + 1:03d}",
                            category=rule["category"],
                            severity=rule["severity"],
                            title=rule["title"],
                            description=rule["description"],
                            attack_vector=rule["attack_vector"],
                            target_component=rule["target_component"],
                        )
                    )
                    evidence_chain.append(
                        EvidenceRecord(
                            kind=EvidenceRecordKind.HEURISTIC,
                            source=f"attack:{category.value}",
                            detail=rule["title"],
                            digest=_digest_text(rule["title"]),
                        )
                    )
                axes_report[category.value] = verdict
                continue

            justification = evidence.get(category.value)
            if justification:
                axes_report[category.value] = "NON_APPLICABLE"
                evidence_sources.append(f"{category.value}: {justification}")
                evidence_chain.append(
                    EvidenceRecord(
                        kind=EvidenceRecordKind.GIT,
                        source=f"evidence:{category.value}",
                        detail=justification,
                        digest=_digest_text(justification),
                    )
                )
            else:
                axes_report[category.value] = "UNKNOWN"
                axes_unknown.append(category.value)

        axes_unknown = sorted(axes_unknown)
        highest = _compute_highest_severity(vulnerabilities)
        is_blocked = _is_blocking_severity(highest)
        definitive = sum(1 for verdict in axes_report.values() if verdict != "UNKNOWN")
        mode_tag = (
            "hybrid-fast-guard+nli"
            if self.judge_engine is not None
            or (self.enable_semantic_judge and self.router is not None)
            else "heuristic-pattern-matcher"
        )
        judge_note = (
            f" Juízes/Evidências: {'; '.join(evidence_sources)}." if evidence_sources else ""
        )
        narrative = (
            f"[analysis_mode={mode_tag}|coverage={definitive}/5] O Red Team identificou "
            f"{len(vulnerabilities)} vulnerabilidades conceituais no plano {plan_id}. "
            f"Severidade máxima: {highest.value}. "
            f"Bloqueio de avanço para implementação: {'SIM' if is_blocked else 'NÃO'}. "
            f"Eixos UNKNOWN (sem veredito definitivo): {len(axes_unknown)}.{judge_note}"
        )
        return RedTeamAttackReport(
            plan_id=plan_id,
            total_vulnerabilities=len(vulnerabilities),
            vulnerabilities=vulnerabilities,
            highest_severity=highest,
            attack_narrative=narrative,
            is_blocked=is_blocked,
            axes_report=axes_report,
            axes_unknown=axes_unknown,
            evidence_sources=evidence_sources,
            ast_findings=[finding.detail for finding in ast_findings],
            evidence_chain=evidence_chain,
        )

    def re_verify(
        self,
        transcendence_plan: TranscendencePlan,
        attack_report: RedTeamAttackReport | None = None,
        independent_evidence: dict[str, list[str]] | None = None,
    ) -> RedTeamAttackReport:
        """Execute Phase 1.7: Re-verify hardenings, invariants, residual risk, and architecture."""
        valid_invariants = [
            inv.strip()
            for inv in transcendence_plan.structural_invariants
            if not _is_placeholder_or_empty(inv)
        ]
        ctx = _ReVerifyContext(valid_invariants=valid_invariants)
        evidence_map = self._independent_evidence_map(attack_report, independent_evidence)

        self._check_residual_risk(transcendence_plan, ctx)
        if attack_report is not None:
            self._audit_attack_coverage(
                attack_report, transcendence_plan.hardenings, ctx, evidence_map
            )
        self._audit_remaining_hardenings(transcendence_plan.hardenings, ctx, evidence_map)
        self._scan_architecture_threats(transcendence_plan.transcended_architecture, ctx)

        highest = _compute_highest_severity(ctx.residual_vulns)
        is_blocked = _is_blocking_severity(highest)
        narrative = self._build_reverify_narrative(transcendence_plan, ctx, highest, is_blocked)

        # IMP-0054 / ADR-046: re-verification inherits the per-axis coverage decided in
        # Phase 1.5 — confidence is computed over the same axes it verified.
        inherited_axes = attack_report.axes_report if attack_report is not None else {}
        inherited_unknown = attack_report.axes_unknown if attack_report is not None else []
        inherited_sources = attack_report.evidence_sources if attack_report is not None else []

        return RedTeamAttackReport(
            plan_id=transcendence_plan.plan_id,
            total_vulnerabilities=len(ctx.residual_vulns),
            vulnerabilities=ctx.residual_vulns,
            highest_severity=highest,
            attack_narrative=narrative,
            is_blocked=is_blocked,
            axes_report=inherited_axes,
            axes_unknown=inherited_unknown,
            evidence_sources=inherited_sources,
        )

    @staticmethod
    def _independent_evidence_map(
        attack_report: RedTeamAttackReport | None,
        explicit: dict[str, list[str]] | None,
    ) -> dict[RedTeamThreatCategory, list[str]]:
        """Collect evidence that does not originate from the hardening proposal itself."""
        evidence: dict[RedTeamThreatCategory, list[str]] = {}
        if attack_report is not None:
            for vuln in attack_report.vulnerabilities:
                if (
                    vuln.evidence_kind == AdversarialEvidenceKind.AST_STRUCTURAL
                    and vuln.evidence_detail
                ):
                    evidence.setdefault(vuln.category, []).append(vuln.evidence_detail)
        for raw_category, items in (explicit or {}).items():
            try:
                category = RedTeamThreatCategory(raw_category)
            except ValueError:
                continue
            evidence.setdefault(category, []).extend(str(item) for item in items)
        return evidence

    @staticmethod
    def _check_residual_risk(plan: TranscendencePlan, ctx: _ReVerifyContext) -> None:
        risk_level = plan.residual_risk.strip().upper()
        if risk_level in ("LOW", "MEDIUM", "NONE"):
            return
        severity = (
            RedTeamVulnerabilitySeverity.CRITICAL
            if risk_level == "CRITICAL"
            else RedTeamVulnerabilitySeverity.HIGH
        )
        label = risk_level or "<VAZIO>"
        ctx.residual_vulns.append(
            RedTeamVulnerability(
                id=ctx.next_id("RESIDUAL-RISK"),
                category=RedTeamThreatCategory.FAULT_TOLERANCE,
                severity=severity,
                title=f"Risco Residual Não Aceitável ({label})",
                description=f"TranscendencePlan declarou residual_risk='{plan.residual_risk}', bloqueando Fase 1.7.",
                attack_vector="Risco residual elevado ou não reconhecido aceito sem blindagem.",
                target_component="transcendence_plan.residual_risk",
            )
        )

    @classmethod
    def _audit_attack_coverage(
        cls,
        attack_report: RedTeamAttackReport,
        hardenings: list[TranscendenceHardening],
        ctx: _ReVerifyContext,
        evidence_map: dict[RedTeamThreatCategory, list[str]] | None = None,
    ) -> None:
        hardenings_by_id: dict[str, list[TranscendenceHardening]] = {}
        for hardening in hardenings:
            hardenings_by_id.setdefault(hardening.vulnerability_id, []).append(hardening)
        for vuln in attack_report.vulnerabilities:
            matched = hardenings_by_id.get(vuln.id, [])
            if not matched:
                ctx.add_from_vuln(
                    vuln,
                    title=f"Vulnerabilidade Não Coberta: {vuln.title}",
                    description=f"{vuln.description} (Sem TranscendenceHardening cobrindo '{vuln.id}')",
                )
                continue
            cls._evaluate_matched_hardenings(vuln, matched, ctx, evidence_map)

    @staticmethod
    def _evaluate_matched_hardenings(
        vuln: RedTeamVulnerability,
        matched: list[TranscendenceHardening],
        ctx: _ReVerifyContext,
        evidence_map: dict[RedTeamThreatCategory, list[str]] | None = None,
    ) -> None:
        failure_reasons: list[str] = []
        for hardening in matched:
            ctx.checked_hardening_ids.add(id(hardening))
            failure_reasons.extend(
                _validate_hardening(
                    hardening,
                    ctx.valid_invariants,
                    vuln.category,
                    independent_evidence=evidence_map,
                )
            )
        if not failure_reasons:
            ctx.mitigated_categories.add(vuln.category)
            return
        eff_sev = (
            vuln.severity
            if _is_blocking_severity(vuln.severity)
            else RedTeamVulnerabilitySeverity.HIGH
        )
        ctx.add_from_vuln(
            vuln,
            title=f"Mitigação Insuficiente para {vuln.id}: {vuln.title}",
            description="; ".join(dict.fromkeys(failure_reasons)),
            severity=eff_sev,
        )

    @classmethod
    def _audit_remaining_hardenings(
        cls,
        hardenings: list[TranscendenceHardening],
        ctx: _ReVerifyContext,
        evidence_map: dict[RedTeamThreatCategory, list[str]] | None = None,
    ) -> None:
        for hardening in hardenings:
            if id(hardening) in ctx.checked_hardening_ids:
                continue
            reasons = _validate_hardening(
                hardening, ctx.valid_invariants, independent_evidence=evidence_map
            )
            inferred_cat = _infer_category_from_text(hardening.original_weakness)
            if reasons:
                ctx.residual_vulns.append(
                    RedTeamVulnerability(
                        id=ctx.next_id(hardening.vulnerability_id),
                        category=inferred_cat or RedTeamThreatCategory.FAULT_TOLERANCE,
                        severity=RedTeamVulnerabilitySeverity.HIGH,
                        title=f"Hardening Hollow ou Sem Invariante ({hardening.vulnerability_id or 'sem ID'})",
                        description="; ".join(dict.fromkeys(reasons)),
                        attack_vector="Defesa superficial ou placeholder sem invariante formal.",
                        target_component="transcendence_plan.hardenings",
                    )
                )
                continue
            cls._register_valid_hardening_signals(hardening, inferred_cat, ctx, evidence_map)

    @staticmethod
    def _register_valid_hardening_signals(
        hardening: TranscendenceHardening,
        inferred_cat: RedTeamThreatCategory | None,
        ctx: _ReVerifyContext,
        evidence_map: dict[RedTeamThreatCategory, list[str]] | None = None,
    ) -> None:
        probe = hardening.probe
        if probe is not None and probe.outcome in (ProbeOutcome.RED, ProbeOutcome.GREEN):
            try:
                ctx.mitigated_categories.add(RedTeamThreatCategory(probe.probe_rule))
            except ValueError:
                pass
        external = " ".join((evidence_map or {}).get(inferred_cat, [])) if inferred_cat else ""
        if inferred_cat is not None and (not hardening.template_generated or external):
            ctx.mitigated_categories.add(inferred_cat)
        if hardening.template_generated:
            # A template proposal can only register mitigation backed by independent evidence.
            for cat in RedTeamThreatCategory:
                if external and _has_mitigation_signal(external, cat):
                    ctx.mitigated_categories.add(cat)
            return
        combined = f"{hardening.transcendence_strategy} {hardening.formal_invariant} {hardening.resilience_mechanism}"
        for cat in RedTeamThreatCategory:
            if _has_mitigation_signal(combined, cat):
                ctx.mitigated_categories.add(cat)

    @staticmethod
    def _scan_architecture_threats(transcended_architecture: str, ctx: _ReVerifyContext) -> None:
        arch_lower = transcended_architecture.lower()
        if not arch_lower.strip():
            return
        flagged = {
            v.category
            for v in ctx.residual_vulns
            if v.target_component != "transcendence_plan.residual_risk"
        }
        for rule in _THREAT_RULES:
            rule_cat = rule["category"]
            if rule_cat in flagged:
                continue
            patterns = (
                [p for p in _patterns_for(rule) if p not in _BENIGN_TOPIC_PATTERNS]
                if rule_cat in ctx.mitigated_categories
                else _patterns_for(rule)
            )
            if any(re.search(pattern, arch_lower) for pattern in patterns):
                ctx.residual_vulns.append(
                    RedTeamVulnerability(
                        id=ctx.next_id(),
                        category=rule_cat,
                        severity=rule["severity"],
                        title=f"Ameaça Não Mitigada na Arquitetura Transcendida: {rule['title']}",
                        description=f"{rule['description']} (Detectado em transcended_architecture sem invariante)",
                        attack_vector=rule["attack_vector"],
                        target_component="transcendence_plan.transcended_architecture",
                    )
                )

    @staticmethod
    def _build_reverify_narrative(
        plan: TranscendencePlan,
        ctx: _ReVerifyContext,
        highest: RedTeamVulnerabilitySeverity,
        is_blocked: bool,
    ) -> str:
        prefix = (
            f"[analysis_mode=heuristic-pattern-matcher] "
            f"Re-verificação adversarial da Fase 1.7 para o plano {plan.plan_id}: "
        )
        stats = f"{len(plan.hardenings)} hardenings e {len(ctx.valid_invariants)} invariantes (residual_risk={plan.residual_risk})"
        if not ctx.residual_vulns:
            return f"{prefix}{stats} auditados com 0 falhas residuais. Selo concedido."
        ids = ", ".join(
            f"{v.id}({v.category.value}/{v.severity.value})" for v in ctx.residual_vulns
        )
        return (
            f"{prefix}{len(ctx.residual_vulns)} falhas residuais detectadas [{ids}] após "
            f"auditoria de {stats}. Severidade máxima: {highest.value}. "
            f"Bloqueio: {'SIM' if is_blocked else 'NÃO'}."
        )

    def generate_chaos_matrix(self, transcendence_plan: TranscendencePlan) -> list[ChaosTestCase]:
        """Synthesize mandatory Chaos Test cases for Shift-Left TDD based on hardenings."""
        chaos_cases = [
            ChaosTestCase(
                case_id=f"CHAOS-{i:03d}",
                vulnerability_id=h.vulnerability_id,
                name=f"Injeção de Caos: {h.transcendence_strategy}",
                category="CHAOS",
                injection_trigger=f"Injetar falha artificial simulando {h.original_weakness.lower()}",
                expected_behavior=(
                    f"Sistema contém falha via {h.resilience_mechanism} e preserva invariante: "
                    f"{h.formal_invariant}"
                ),
                tdd_scenario=f"test_chaos_{h.vulnerability_id.lower().replace('-', '_')}_{i}",
            )
            for i, h in enumerate(transcendence_plan.hardenings, start=1)
        ]
        if not chaos_cases:
            chaos_cases.append(
                ChaosTestCase(
                    case_id="CHAOS-001",
                    vulnerability_id="",
                    name="Injeção de Caos Baseline: Timeout e Cancelamento",
                    category="CHAOS",
                    injection_trigger="Simular interrupção abrupta de sinal (SIGINT/Timeout)",
                    expected_behavior="Garante que recursos abertos sejam encerrados limpos e sem vazamentos",
                    tdd_scenario="test_chaos_baseline_cancellation",
                )
            )
        return chaos_cases
