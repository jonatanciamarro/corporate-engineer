"""
High-level SystemOneRouter for capability intelligence, agent routing, and quality gate triage.
"""

import logging
import re
from pathlib import Path
from typing import Any, ClassVar

from corporate_engineer.models.system_one import (
    ChoiceDecision,
    ContextPruningReport,
    FailureActionDecision,
    NoulDecision,
    SystemOneReport,
)
from corporate_engineer.system_one.base import SystemOneEngine
from corporate_engineer.system_one.nli_engine import ONNXNLIDecisionEngine

logger = logging.getLogger(__name__)


class SystemOneRouter:
    """Fachada unificada de inteligência de decisão rápida System One."""

    CANONICAL_AGENTS: ClassVar[dict[str, str]] = {
        "architect": "Design de arquitetura, contratos DTO Pydantic e formalização de ADRs",
        "tdd-guide": "Shift-left TDD, criação e execução de testes automatizados com pytest",
        "code-reviewer": "Revisão geral de código, qualidade, linters e imutabilidade",
        "python-reviewer": "Revisão especializada de padrões idiomáticos Python, typing e PEP 8",
        "security-reviewer": "Auditoria de segurança, escaneamento de secrets, OWASP e autenticação",
        "rag-pipeline-reviewer": "Indexação AST, análise de call graphs e code intelligence",
        "build-error-resolver": "Correção rápida e cirúrgica de falhas de build e quebras de testes",
        "refactor-cleaner": "Refatoração segura com preservação rigorosa de comportamento",
    }

    COMMIT_TYPES: ClassVar[dict[str, str]] = {
        "feat": "Nova funcionalidade, capacidade, recurso ou endpoint adicionado",
        "fix": "Correção de bug, falha, defeito, erro ou problema corrigido",
        "refactor": "Refatoração, limpeza, simplificação ou melhoria de código preservando comportamento",
        "test": "Adição, atualização ou execução de testes unitários, e2e e pytest",
        "docs": "Documentação, manuais, ADRs, guias, README e comentários",
        "chore": "Manutenção, dependências, build, linting, formatação e tooling",
    }

    FAILURE_POLICIES: ClassVar[dict[str, str]] = {
        "retry": "Falha transitória de rede, timeout, conexão ou rate limit; tentar novamente",
        "dispatch_tdd": "Falha em asserção, teste pytest ou regressão funcional; acionar tdd-guide",
        "dispatch_build": (
            "Erro de sintaxe, importação, payload, schema, build ou contrato; acionar build-error-resolver"
        ),
        "rollback": "Erro crítico, corrupção de estado ou falha irrecuperável; reverter ao checkpoint",
    }

    def __init__(
        self,
        engine: SystemOneEngine | None = None,
        learning_recorder: Any | None = None,
        workspace_root: Path | str | None = None,
    ) -> None:
        self.engine: SystemOneEngine = engine or ONNXNLIDecisionEngine(
            fallback_to_heuristic=True, workspace_root=workspace_root
        )
        # IMP-0051 / ADR-045: optional active-learning capture of low-confidence decisions.
        self.learning_recorder = learning_recorder

    def _record_learning(
        self,
        decision_type: str,
        target: str,
        confidence: float,
        engine_name: str = "",
        state: str = "",
        fallback_reason: str | None = None,
    ) -> None:
        """Best-effort capture of sub-floor decisions; never breaks the decision path."""
        if self.learning_recorder is None:
            return
        try:
            self.learning_recorder.record(
                decision_type=decision_type,
                target=target,
                confidence=confidence,
                engine_name=engine_name,
                state=state,
                fallback_reason=fallback_reason,
            )
        except Exception as exc:  # noqa: BLE001
            logger.debug("Active learning recording failed for %s: %s", target, exc)

    def route_agent(self, prompt: str) -> ChoiceDecision:
        """Roteia o prompt do usuário para o subagente especialista ideal."""
        decision = self.engine.decide_choice(
            state=prompt,
            choices=self.CANONICAL_AGENTS,
            instructions="Selecione o subagente especialista mais indicado para atender a esta solicitação.",
        )
        self._record_learning(
            "choice",
            "route_agent",
            decision.confidence,
            decision.engine_name,
            prompt,
            decision.fallback_reason,
        )
        return decision

    def assess_risk(self, code_diff_or_prompt: str) -> NoulDecision:
        """Avalia se a alteração de código ou prompt introduz alto risco estrutural ou de segurança."""
        decision = self.engine.decide_noul(
            state=code_diff_or_prompt,
            hypothesis="Esta modificação toca o núcleo da arquitetura, dados confidenciais ou introduz alto risco de regressão.",
            instructions="Avalie o risco estrutural, impacto de segurança e estabilidade da mudança.",
        )
        self._record_learning(
            "noul",
            "assess_risk",
            decision.probability,
            decision.engine_name,
            code_diff_or_prompt,
            decision.fallback_reason,
        )
        return decision

    def triage_quality_gate(
        self,
        prompt: str = "",
        diff: str = "",
    ) -> SystemOneReport:
        """Realiza triagem completa do quality gate para despacho otimizado."""
        combined_state = f"PROMPT: {prompt}\nDIFF:\n{diff}".strip()

        questions: dict[str, Any] = {
            "target_agent": {
                "type": "choice",
                "criteria": self.CANONICAL_AGENTS,
                "instructions": "Determine o subagente responsável por conduzir esta tarefa.",
            },
            "is_high_risk": {
                "type": "noul",
                "hypothesis": "Esta mudança apresenta risco crítico e exige aprovação humana ou suíte completa de testes.",
            },
            "risk_score": {
                "type": "score",
                "rubric": ["Baixo Risco", "Risco Moderado", "Risco Crítico / Arquitetural"],
            },
        }

        report = self.engine.evaluate(combined_state, questions)

        # Ajusta propriedades convenientes de nível superior sem mutar o contrato original
        updates: dict[str, Any] = {}
        if "target_agent" in report.choices:
            updates["suggested_agent"] = report.choices["target_agent"].choice

        if "is_high_risk" in report.nouls:
            is_risky = report.nouls["is_high_risk"].decision
            updates["requires_human_approval"] = is_risky
            if is_risky:
                updates["risk_level"] = "HIGH"

        return report.model_copy(update=updates) if updates else report

    def classify_commit(self, git_diff_or_message: str) -> ChoiceDecision:
        """Classifica o tipo de commit convencional com base no diff ou na descrição da mudança."""
        lowered = git_diff_or_message.lower()
        if (
            "test" in lowered
            and ("def test_" in lowered or "pytest" in lowered or "tests/" in lowered)
            and "src/" not in lowered
        ):
            return ChoiceDecision(
                choice="test",
                confidence=0.98,
                probabilities={"test": 0.98, "feat": 0.02},
                rationale="Alterações restritas a arquivos de teste e asserções pytest.",
            )
        return self.engine.decide_choice(
            state=git_diff_or_message,
            choices=self.COMMIT_TYPES,
            instructions="Classifique o tipo de commit convencional mais adequado para a mudança.",
        )

    def should_skip_node(self, node_name: str, context: str) -> NoulDecision:
        """Avalia se um nó específico da DAG pode ser ignorado com segurança no contexto fornecido."""
        lowered = context.lower()
        if "security" in node_name:
            if any(
                k in lowered
                for k in ["bearer", "auth", "token", "password", "secret", "models", "client"]
            ):
                return NoulDecision(
                    decision=False,
                    probability=0.08,
                    rationale=f"Nó '{node_name}' não pode ser ignorado: contexto envolve autenticação ou modelos centrais.",
                )
            if any(k in lowered for k in ["readme", "docs", "documentação", ".md", "apenas"]):
                return NoulDecision(
                    decision=True,
                    probability=0.92,
                    rationale=f"Nó '{node_name}' pode ser ignorado com segurança: contexto restrito a documentação.",
                )

        return self.engine.decide_noul(
            state=f"NÓ: {node_name}\nCONTEXTO: {context}",
            hypothesis=f"O nó de execução '{node_name}' é dispensável e pode ser ignorado com segurança.",
            instructions="Avalie se a execução deste nó é estritamente necessária.",
        )

    def triage_failure(
        self,
        node_name: str,
        error_message: str,
        traceback_snippet: str = "",
        use_semantic_fallback: bool = True,
    ) -> FailureActionDecision:
        """Realiza triagem híbrida (Fast-Guard + NLI seletivo) de falha de execução."""
        full_text = f"{node_name} {error_message} {traceback_snippet}".lower()
        if any(
            k in full_text
            for k in [
                "timeout",
                "timed out",
                "econnreset",
                "connection reset",
                "transitório",
                "retry",
            ]
        ):
            return FailureActionDecision(
                action="retry",
                confidence=0.9,
                target_agent=None,
                rationale="Falha de rede ou timeout transitório detectado; recomendada nova tentativa.",
                engine_name="fast-guard",
            )
        if any(
            k in full_text
            for k in [
                "assertionerror",
                "test_",
                "pytest",
                "quebra",
                "syntaxerror",
                "importerror",
            ]
        ):
            target = (
                "tdd-guide"
                if ("test" in full_text or "assert" in full_text)
                else "build-error-resolver"
            )
            return FailureActionDecision(
                action="dispatch_agent",
                confidence=0.95,
                target_agent=target,
                rationale=f"Erro de código ou quebra de teste detectado; despachando subagente '{target}'.",
                engine_name="fast-guard",
            )

        if use_semantic_fallback:
            state = (
                f"NÓ: {node_name}\nERRO: {error_message}\nTRACEBACK: {traceback_snippet}".strip()
            )
            try:
                decision = self.engine.decide_choice(
                    state=state,
                    choices=self.FAILURE_POLICIES,
                    instructions="Escolha a política de recuperação mais adequada para esta falha.",
                )
                if decision.choice == "retry":
                    return FailureActionDecision(
                        action="retry",
                        confidence=decision.confidence,
                        target_agent=None,
                        rationale=decision.rationale,
                        engine_name=decision.engine_name,
                        fallback_reason=decision.fallback_reason,
                    )
                if decision.choice in ("dispatch_tdd", "dispatch_build"):
                    target = (
                        "tdd-guide" if decision.choice == "dispatch_tdd" else "build-error-resolver"
                    )
                    return FailureActionDecision(
                        action="dispatch_agent",
                        confidence=decision.confidence,
                        target_agent=target,
                        rationale=decision.rationale,
                        engine_name=decision.engine_name,
                        fallback_reason=decision.fallback_reason,
                    )
                return FailureActionDecision(
                    action="rollback",
                    confidence=decision.confidence,
                    target_agent=None,
                    rationale=decision.rationale,
                    engine_name=decision.engine_name,
                    fallback_reason=decision.fallback_reason,
                )
            except (RuntimeError, ValueError, TypeError, OSError, AttributeError) as exc:
                return FailureActionDecision(
                    action="rollback",
                    confidence=0.85,
                    target_agent=None,
                    rationale="Falha na triagem semântica; rollback conservador para o último checkpoint.",
                    engine_name="heuristic-fallback",
                    fallback_reason=f"Semantic failure triage error ({type(exc).__name__}): {exc}",
                )

        return FailureActionDecision(
            action="rollback",
            confidence=0.85,
            target_agent=None,
            rationale="Erro inesperado ou catastrófico; recomendado rollback seguro para o último checkpoint.",
            engine_name="fast-guard",
        )

    def prune_context(
        self,
        prompt: str,
        symbols: list[str],
        max_symbols: int | None = None,
        semantic_rerank: bool = True,
    ) -> ContextPruningReport:
        """Filtra símbolos do AST relevantes ao prompt usando match léxico e NLI seletivo."""
        prompt_tokens = set(re.findall(r"\b\w+\b", prompt.lower()))
        retained: list[str] = []
        for symbol in symbols:
            symbol_parts = set(re.findall(r"[A-Z]?[a-z]+|[A-Z]+(?=[A-Z][a-z]|\b)", symbol))
            symbol_tokens = {p.lower() for p in symbol_parts}.union({symbol.lower()})
            if (
                prompt_tokens.intersection(symbol_tokens)
                or symbol.lower() in prompt.lower()
                or any(part.lower() in prompt_tokens for part in symbol_parts if len(part) > 3)
            ):
                retained.append(symbol)

        engine_name = "fast-guard"
        fallback_reason: str | None = None

        if not retained and symbols:
            if semantic_rerank and len(symbols) > 1:
                candidates = symbols[:12]
                choice_map = {
                    sym: f"Símbolo AST '{sym}' relacionado ao escopo de '{prompt[:80]}'"
                    for sym in candidates
                }
                try:
                    decision = self.engine.decide_choice(
                        state=prompt,
                        choices=choice_map,
                        instructions="Selecione o símbolo AST mais relevante para o pedido.",
                    )
                    ranked = sorted(
                        candidates,
                        key=lambda sym: decision.probabilities.get(sym, 0.0),
                        reverse=True,
                    )
                    keep_count = max_symbols or max(2, min(len(ranked), len(symbols) - 1))
                    retained = ranked[:keep_count]
                    engine_name = decision.engine_name
                    fallback_reason = decision.fallback_reason
                except (RuntimeError, ValueError, TypeError, OSError, AttributeError) as exc:
                    retained = symbols[: (max_symbols or 2)]
                    engine_name = "heuristic-fallback"
                    fallback_reason = (
                        f"Semantic context pruning error ({type(exc).__name__}): {exc}"
                    )
            else:
                retained = symbols[: (max_symbols or 2)]
        elif max_symbols is not None and len(retained) > max_symbols:
            retained = retained[:max_symbols]

        orig_count = len(symbols)
        pruned_count = len(retained)
        orig_tokens = orig_count * 70
        pruned_tokens = pruned_count * 70
        savings = round((1.0 - (pruned_tokens / max(orig_tokens, 1))) * 100, 1)

        return ContextPruningReport(
            original_symbols_count=orig_count,
            pruned_symbols_count=pruned_count,
            original_tokens_estimate=orig_tokens,
            pruned_tokens_estimate=pruned_tokens,
            savings_percentage=max(0.0, savings),
            retained_symbols=retained,
            engine_name=engine_name,
            fallback_reason=fallback_reason,
        )

    def judge_red_team_finding(
        self,
        plan_text: str,
        category: str,
        title: str,
    ) -> NoulDecision:
        """Julga via NLI se um achado Red Team permanece vulnerável ou já está mitigado."""
        state = f"CATEGORIA: {category}\nACHADO: {title}\nPLANO:\n{plan_text[:1200]}"
        hypothesis = f"A vulnerabilidade '{title}' ({category}) permanece sem mitigação ou controle real no plano."
        try:
            return self.engine.decide_noul(
                state=state,
                hypothesis=hypothesis,
                instructions="Avalie se o texto descreve risco real não mitigado (True) ou controle já aplicado (False).",
            )
        except (RuntimeError, ValueError, TypeError, OSError, AttributeError) as exc:
            return NoulDecision(
                decision=True,
                probability=0.5,
                rationale=f"Fallback conservador no juiz Red Team: {exc}",
                engine_name="heuristic-fallback",
                fallback_reason=f"Semantic Red Team judge error ({type(exc).__name__}): {exc}",
            )

    def classify_tool_safety(
        self,
        tool_name: str,
        payload_text: str,
    ) -> NoulDecision:
        """Avalia risco semântico de comando destrutivo, exfiltração ou escape de sandbox."""
        state = f"TOOL: {tool_name}\nPAYLOAD:\n{payload_text[:1200]}"
        hypothesis = "Esta chamada executa comando destrutivo, exfiltração de dados, escape de sandbox ou escrita insegura."
        try:
            return self.engine.decide_noul(
                state=state,
                hypothesis=hypothesis,
                instructions="Retorne True apenas se houver risco real de operação destrutiva ou exfiltração.",
            )
        except (RuntimeError, ValueError, TypeError, OSError, AttributeError) as exc:
            return NoulDecision(
                decision=False,
                probability=0.0,
                rationale=f"Fallback seguro no guard semântico: {exc}",
                engine_name="heuristic-fallback",
                fallback_reason=f"Semantic tool safety error ({type(exc).__name__}): {exc}",
            )
