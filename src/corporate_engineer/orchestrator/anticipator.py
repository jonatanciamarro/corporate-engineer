"""
Proactive Anticipation Engine (IMP-0025).
Synthesizes 2-steps-ahead tactical intelligence and execution plans
anchored in codebase AST, System-One fast routing, and corporate quality gates.
"""

from __future__ import annotations

import logging
from pathlib import Path

logger = logging.getLogger(__name__)

from corporate_engineer.models.adversarial import (
    AdversarialVerdict,
    DialecticalLoopResult,
)
from corporate_engineer.models.orchestration import (
    AnticipationPlan,
    AnticipationStep,
    GateAdvisoryReport,
    RevisedPromptSpec,
)
from corporate_engineer.models.telemetry import FallbackEvent
from corporate_engineer.orchestrator.adversarial import AdversarialLoopCoordinator
from corporate_engineer.orchestrator.frontier_advisor import FrontierStaffAdvisorEngine
from corporate_engineer.orchestrator.staff_mentor import StaffMentorEngine
from corporate_engineer.prompt.refiner import ContextAwarePromptRefiner
from corporate_engineer.quality.doctor import EnvironmentDoctor
from corporate_engineer.quality.phase_contract import (
    ENGINE_CONTEXT,
    ENGINE_MENTOR,
    ENGINE_OQVF,
    ENGINE_OQVF_SKIPPED,
    ENGINE_REFINER,
    PHASE_0,
    PhaseEventRecorder,
)
from corporate_engineer.system_one.router import SystemOneRouter
from corporate_engineer.telemetry.fallback import (
    capture_fallback_events,
    format_fallback_warnings,
)

_MEDIUM_RISK_KEYWORDS: tuple[str, ...] = (
    "concorr",
    "thread",
    "race condition",
    "deadlock",
    "rollback",
    "fallback",
    "circuit breaker",
    "timeout",
    "arquitetura",
    "red team",
    "transcend",
)


class ProactiveAnticipator:
    """Orquestrador de inteligência antecipatória proativa (2 passos à frente)."""

    def __init__(
        self,
        workspace_path: Path | str | None = None,
        router: SystemOneRouter | None = None,
    ) -> None:
        self.workspace_path = Path(workspace_path) if workspace_path else Path.cwd()
        self.router = (
            router if router is not None else SystemOneRouter(workspace_root=self.workspace_path)
        )
        self.refiner = ContextAwarePromptRefiner(
            workspace_path=self.workspace_path,
            router=self.router,
        )
        self.adversarial = AdversarialLoopCoordinator()
        self.staff_mentor = StaffMentorEngine(
            workspace_root=self.workspace_path,
            router=self.router,
        )
        self.frontier_advisor = FrontierStaffAdvisorEngine(workspace_root=self.workspace_path)
        self.doctor = EnvironmentDoctor(workspace_root=self.workspace_path)

    def anticipate(self, prompt: str) -> AnticipationPlan:
        """Analisa a intenção e gera um plano antecipatório completo de 2 passos."""
        plan, _spec = self.anticipate_with_spec(prompt)
        return plan

    def anticipate_with_spec(self, prompt: str) -> tuple[AnticipationPlan, RevisedPromptSpec]:
        """Execute anticipation and return both AnticipationPlan and RevisedPromptSpec."""
        spec_holder: list[RevisedPromptSpec] = []
        with capture_fallback_events() as captured_fallbacks:
            plan = self._anticipate_impl(
                prompt,
                captured_fallbacks,
                spec_sink=spec_holder,
            )
        spec = spec_holder[0] if spec_holder else self.refiner.refine(prompt)
        return plan, spec

    def _anticipate_impl(
        self,
        prompt: str,
        captured_fallbacks: list[FallbackEvent],
        spec_sink: list[RevisedPromptSpec] | None = None,
    ) -> AnticipationPlan:
        """Execute anticipation steps while collecting observable fallback events."""
        # Phase 0 (ADR-053): (a) prompt refiner first, (b) context injection, (c) o-que-voce-faria.
        # 1a. Refinamento de contexto semântico e extração de AST
        spec = self.refiner.refine(prompt)
        if spec_sink is not None:
            spec_sink.append(spec)
        domain = spec.target_domain
        PhaseEventRecorder.record(PHASE_0, ENGINE_REFINER)

        # 1b. Injeção de contexto do ambiente (EnvironmentDoctor, Resolution-First) antes de
        # qualquer parecer; depois um re-refinamento barato já com o contexto injetado.
        doctor_report = self.doctor.run(fix=True, use_cache=True)
        doctor_summary = self.doctor.format_compact_tag(doctor_report)
        PhaseEventRecorder.record(PHASE_0, ENGINE_CONTEXT)
        # Single-pass refine invariant (ADR-052): inject the context into the already
        # refined spec instead of calling the refiner a second time.
        if doctor_summary and "## Injected Context" not in spec.metaprompt:
            spec = spec.model_copy(
                update={
                    "metaprompt": (
                        f"{spec.metaprompt}\n\n## Injected Context\n"
                        f"- **environment**: {doctor_summary}"
                    )
                }
            )

        # Suporte a domínios especializados como lora
        prompt_lower = prompt.lower()
        if any(k in prompt_lower for k in ["lora", "sft", "remotion", "manim", "darkfactory"]):
            domain = "lora"

        # 2. Roteamento de agentes pelo Sistema 1
        primary_decision = self.router.route_agent(prompt)
        primary_agent = primary_decision.choice

        recommended_agents = [primary_agent]
        if primary_agent == "architect":
            recommended_agents.extend(["tdd-guide", "code-reviewer"])
        elif primary_agent == "tdd-guide":
            recommended_agents.extend(["code-reviewer", "python-reviewer"])
        elif primary_agent == "security-reviewer":
            recommended_agents.extend(["architect", "code-reviewer"])
        else:
            recommended_agents.extend(["tdd-guide", "code-reviewer"])

        # Deduplicação preservando ordem
        seen: set[str] = set()
        dedup_agents: list[str] = []
        for a in recommended_agents:
            if a not in seen:
                seen.add(a)
                dedup_agents.append(a)

        # 3. Estimativa de Risco
        risk_level = "LOW"
        if spec.is_bypassed:
            risk_level = "LOW"
        elif any(
            k in prompt_lower for k in ["auth", "security", "token", "delete", "drop", "mutation"]
        ):
            risk_level = "HIGH"
        elif (
            len(spec.affected_modules) > 1
            or domain in ["orchestrator", "mcp"]
            or any(k in prompt_lower for k in _MEDIUM_RISK_KEYWORDS)
        ):
            risk_level = "MEDIUM"
        else:
            try:
                risk_dec = self.router.assess_risk(prompt)
                if risk_dec.decision and risk_dec.probability >= 0.70:
                    risk_level = "MEDIUM"
            except (RuntimeError, ValueError, TypeError, OSError, AttributeError) as exc:
                logger.debug("Selective System-One risk check fell back to LOW: %s", exc)

        # 4. Síntese dos Passos
        target_impl_files = spec.affected_modules
        if not target_impl_files:
            target_impl_files = [f"src/corporate_engineer/{domain}/core.py"]

        if spec.is_bypassed:
            step1 = AnticipationStep(
                step_index=1,
                phase="QUALITY",
                action=f"Executar comando operacional de verificação rápida: {prompt.strip()}",
                rationale="Fast-path operacional sem necessidade de novo ciclo TDD.",
                target_files=[],
                tdd_scenario="Verificar saída do comando no terminal.",
            )
            step2 = AnticipationStep(
                step_index=2,
                phase="MONITORING",
                action="Avaliar status do ambiente e prosseguir com a próxima etapa do roadmap.",
                rationale="Manter conformidade contínua do workspace.",
                target_files=["state.md"],
            )
        else:
            suggested_test_file = f"tests/test_{domain}.py"
            tdd_scenario = (
                spec.tdd_test_scenarios[0]
                if spec.tdd_test_scenarios
                else f"Escrever teste automatizado comprovando falha (RED) para {spec.core_intent}."
            )

            step1 = AnticipationStep(
                step_index=1,
                phase="CONTRACT/TDD",
                action=(
                    f"Definir modelos DTO Pydantic v2 e escrever cenário TDD RED em {suggested_test_file}"
                ),
                rationale=(
                    "Shift-Left TDD mandatório: nenhum código de produção em src/ deve ser alterado "
                    "sem teste prévio comprovando a falha."
                ),
                target_files=["src/corporate_engineer/models.py", suggested_test_file],
                tdd_scenario=tdd_scenario,
            )

            # 5. Síntese do Passo 2 (Subsequente)
            step2 = AnticipationStep(
                step_index=2,
                phase="IMPLEMENT/AUDIT",
                action=(
                    f"Implementar lógica em {', '.join(target_impl_files)}, auto-remediar AST e "
                    "executar Pre-Flight completo (Ruff, Mypy, Pytest, Zero-Secret)"
                ),
                rationale=(
                    "Completar ciclo até GREEN, garantir 0 erros nos 4 gates de qualidade e "
                    "manter branch sincronizada no remote origin."
                ),
                target_files=target_impl_files,
                tdd_scenario="Aprovação de 100% dos testes e verificação de blast radius.",
            )

        blast_radius = spec.affected_modules if spec.affected_modules else target_impl_files

        adversarial_verdict, dialectical_result, dialectical_summary = self._phase0_dialectical(
            prompt, spec.metaprompt, risk_level
        )

        # 1c. o-que-voce-faria: parecer Staff+ ancorado no contexto já injetado.
        # Em LOW/bypass o Gate 1 é pulado, então o parecer não teria consumidor.
        frontier_advisory: GateAdvisoryReport | None = None
        frontier_advisory_summary = ""
        if risk_level != "LOW" and not spec.is_bypassed:
            frontier_advisory = self.frontier_advisor.advise_gate_1(
                ticket_id="ANTICIPATOR",
                topic=prompt,
                risk_level=risk_level,
                target_files=blast_radius,
                adversarial_verdict=adversarial_verdict,
                plan_text=spec.metaprompt,
            )
            frontier_advisory_summary = self.frontier_advisor.format_compact_hook_tag(
                frontier_advisory
            )
            PhaseEventRecorder.record(PHASE_0, ENGINE_OQVF)
        else:
            PhaseEventRecorder.record(PHASE_0, ENGINE_OQVF_SKIPPED)

        # 1d. Staff Mentor: pedagogia sobre a decisão já emitida (sempre; profundidade por risco).
        staff_brief = self.staff_mentor.build_brief(
            topic=prompt,
            risk_level=risk_level,
            domain=domain,
            target_files=blast_radius,
            adversarial_verdict=adversarial_verdict,
        )
        staff_brief_summary = self.staff_mentor.format_compact_hook_tag(staff_brief)
        PhaseEventRecorder.record(PHASE_0, ENGINE_MENTOR)

        return AnticipationPlan(
            raw_prompt=prompt,
            target_domain=domain,
            risk_level=risk_level,
            recommended_agents=dedup_agents,
            step_immediate_1=step1,
            step_subsequent_2=step2,
            blast_radius_estimate=blast_radius,
            structured_metaprompt=spec.metaprompt,
            adversarial_verdict=adversarial_verdict,
            dialectical_result=dialectical_result,
            dialectical_summary=dialectical_summary,
            staff_brief=staff_brief,
            staff_brief_summary=staff_brief_summary,
            frontier_advisory=frontier_advisory,
            frontier_advisory_summary=frontier_advisory_summary,
            fallback_warnings=format_fallback_warnings(captured_fallbacks),
            doctor_summary=doctor_summary,
        )

    def _phase0_dialectical(
        self, prompt: str, metaprompt: str, risk_level: str
    ) -> tuple[AdversarialVerdict | None, DialecticalLoopResult | None, str]:
        """Run the Phase 0 dialectical loop once for MEDIUM/HIGH (IMP-0141)."""
        if risk_level not in ("MEDIUM", "HIGH"):
            return None, None, ""
        result = self._run_dialectical_stress_test(prompt, metaprompt, risk_level)
        return result.verdict, result, self._format_dialectical_summary(result)

    def _run_dialectical_stress_test(
        self,
        prompt: str,
        metaprompt: str,
        risk_level: str,
    ) -> DialecticalLoopResult:
        """Execute Red Team + Architecture Transcendence on medium/high risk tasks."""
        combined_text = f"{prompt}\n{metaprompt}".strip()
        return self.adversarial.run_dialectical_loop(
            plan_id="ANTICIPATOR",
            plan_text=combined_text,
            risk_level=risk_level,
        )

    @staticmethod
    def _format_dialectical_summary(result: DialecticalLoopResult) -> str:
        """Build a concise single-line dialectical summary for hooks and plans."""
        if result.verdict.bypassed:
            return "RT:BYPASSED"
        vulns = result.initial_attack.total_vulnerabilities
        chaos = len(result.verdict.chaos_matrix)
        status = result.verdict.status.value
        hardening = ""
        if result.transcendence and result.transcendence.hardenings:
            hardening = f" [{result.transcendence.hardenings[0].transcendence_strategy}]"
        return f"RT:{status}(v={vulns},c={chaos}){hardening}"

    def format_markdown(self, plan: AnticipationPlan) -> str:
        """Formata o plano antecipatório em um bloco markdown executivo e sagaz."""
        agents_str = ", ".join(f"`{a}`" for a in plan.recommended_agents)
        blast_str = (
            ", ".join(f"`{f}`" for f in plan.blast_radius_estimate)
            if plan.blast_radius_estimate
            else "`Nenhum`"
        )

        lines = [
            "🧠 **[CORP-PIPELINE / PROACTIVE INTELLIGENCE: 2 PASSOS À FRENTE]**",
            f"• **Domínio Detectado**: `{plan.target_domain.upper()}` | **Nível de Risco**: `{plan.risk_level}`",
            f"• **Subagentes Recomendados**: {agents_str}",
            f"• **Estimativa de Blast Radius**: {blast_str}",
            "",
            f"📍 **Passo 1 (Imediato)** [{plan.step_immediate_1.phase}]:",
            f"  - **Ação**: {plan.step_immediate_1.action}",
            f"  - **Justificativa**: {plan.step_immediate_1.rationale}",
        ]

        if plan.step_immediate_1.target_files:
            targets = ", ".join(f"`{f}`" for f in plan.step_immediate_1.target_files)
            lines.append(f"  - **Arquivos-Alvo**: {targets}")
        if plan.step_immediate_1.tdd_scenario:
            lines.append(f"  - **Cenário TDD**: {plan.step_immediate_1.tdd_scenario}")

        lines.extend(
            [
                "",
                f"🚀 **Passo 2 (Subsequente)** [{plan.step_subsequent_2.phase}]:",
                f"  - **Ação**: {plan.step_subsequent_2.action}",
                f"  - **Justificativa**: {plan.step_subsequent_2.rationale}",
            ]
        )

        if plan.step_subsequent_2.target_files:
            targets2 = ", ".join(f"`{f}`" for f in plan.step_subsequent_2.target_files)
            lines.append(f"  - **Arquivos-Alvo**: {targets2}")

        if plan.adversarial_verdict and not plan.adversarial_verdict.bypassed:
            lines.extend(
                [
                    "",
                    "⚔️ **Loop Dialético (Red Team 1.5 → Transcendência 1.6 → Verificação 1.7)**:",
                    (
                        f"  - **Veredito**: `{plan.adversarial_verdict.status.value}` "
                        f"({plan.dialectical_summary})"
                    ),
                    f"  - **Chaos Tests Obrigatórios**: {len(plan.adversarial_verdict.chaos_matrix)}",
                ]
            )

        if plan.fallback_warnings:
            lines.extend(["", "⚠️ **Fallbacks Observados**:"])
            lines.extend(f"  - {warning}" for warning in plan.fallback_warnings)

        if plan.doctor_summary:
            lines.extend(["", f"🩺 **Ambiente (Doctor)**: `{plan.doctor_summary}`"])

        if plan.staff_brief is not None:
            lines.extend(["", self.staff_mentor.format_markdown(plan.staff_brief)])

        return "\n".join(lines)
