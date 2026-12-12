"""
Staff Tech Lead & Mentor Engine (IMP-0045 / ADR-038).
Synthesizes adaptive pedagogical and Senior/Staff interview-defense briefs anchored in
workspace AST symbols, Blast Radius, and Red-Team/Transcendence invariants.
"""

from __future__ import annotations

import ast
import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from corporate_engineer.models import (
    AdversarialVerdict,
    DialecticalLoopResult,
    InterviewDefenseBlock,
    LaymanAnalogyBlock,
    ProductionTipBlock,
    StaffBriefReport,
    StaffMentorDepth,
    StaffQuizFeedback,
    StaffQuizQuestion,
)
from corporate_engineer.orchestrator.mentor_profiles import (
    KnowledgeProfile,
    select_knowledge_profile,
)
from corporate_engineer.rag.cached_ast_indexer import CachedASTCodebaseIndexer
from corporate_engineer.rag.impact import BlastRadiusAnalyzer

__all__ = ["StaffMentorEngine"]

_HIGH_DEPTH_RISKS: frozenset[str] = frozenset({"MEDIUM", "HIGH", "CRITICAL"})
_DEFAULT_TOPIC = "Arquitetura Corporativa, Contratos Imutáveis e Resiliência"

_STAFF_CALIBRATION_SIGNALS: tuple[tuple[str, str], ...] = (
    ("trade-off", "Explicitou trade-offs entre alternativas"),
    ("blast radius", "Considerou raio de impacto e consumidores downstream"),
    ("rollback", "Abordou reversão segura ou contingência"),
    ("lat", "Considerou impacto em latência ou timeouts"),
    ("concorr", "Endereçou concorrência, isolamento ou locks"),
    ("imutab", "Justificou imutabilidade de contratos ou estado"),
    ("observ", "Mencionou telemetria, logs ou auditabilidade"),
    ("test", "Ancorou validação em testes determinísticos"),
)


@dataclass(frozen=True)
class _TargetFacts:
    """Concrete AST facts measured on the confined target files (IMP-0068)."""

    files: tuple[str, ...]
    classes: tuple[str, ...]
    functions: tuple[str, ...]
    biggest_function: str
    biggest_function_loc: int
    max_class: str
    max_class_methods: int
    broad_excepts: int


def _is_broad_handler(node: ast.AST) -> bool:
    """Return True for bare/Exception/BaseException except handlers (IMP-0068)."""
    if not isinstance(node, ast.ExceptHandler):
        return False
    if node.type is None:
        return True
    return isinstance(node.type, ast.Name) and node.type.id in {"Exception", "BaseException"}


class StaffMentorEngine:
    """Adaptive Senior/Staff Tech Lead evaluator, mentor, and interview defense engine."""

    def __init__(self, workspace_root: str | Path = ".", router: Any | None = None) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        # IMP-0051 / ADR-045: optional System-One semantic rubric layer (never lowers grades).
        self.router = router

    def build_brief(
        self,
        topic: str,
        risk_level: str = "MEDIUM",
        domain: str | None = None,
        target_files: list[str] | None = None,
        dialectical_result: DialecticalLoopResult | None = None,
        adversarial_verdict: AdversarialVerdict | None = None,
    ) -> StaffBriefReport:
        """Build an adaptive Staff Tech Lead & Mentor brief anchored in workspace evidence."""
        clean_topic = " ".join(topic.split()).strip() or _DEFAULT_TOPIC
        normalized_risk = risk_level.strip().upper() or "MEDIUM"
        if normalized_risk not in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
            normalized_risk = "MEDIUM"

        profile = select_knowledge_profile(clean_topic, domain)
        effective_domain = (domain or profile.domain).strip().lower() or profile.domain
        evidence_summary = self._collect_workspace_evidence(
            target_files=target_files or [],
            dialectical_result=dialectical_result,
            adversarial_verdict=adversarial_verdict,
        )
        facts = self._scan_target_facts(target_files or [])
        if facts is None:
            # Labeled fallback: no confined target file was measurable.
            analogy = profile.analogy
            tips = list(profile.tips)
            quiz_prompt = profile.quiz_prompt
            quiz_rubric = list(profile.quiz_rubric)
            context_source = "template"
        else:
            analogy = self._derive_analogy(profile, facts, effective_domain)
            tips = self._derive_tips(profile, facts)
            quiz_prompt, quiz_rubric = self._derive_quiz(profile, facts)
            context_source = "ast"

        if normalized_risk not in _HIGH_DEPTH_RISKS:
            return StaffBriefReport(
                topic=clean_topic,
                domain=effective_domain,
                risk_level=normalized_risk,
                depth=StaffMentorDepth.QUICK_TIP,
                evidence_summary=evidence_summary,
                analogy=None,
                production_tips=[tips[0]],
                interview_defense=None,
                quiz_challenge=None,
                context_source=context_source,
            )

        star_narrative = (
            f"Situação/Tarefa: Ao tratar '{clean_topic}' (domínio `{effective_domain}`, risco `{normalized_risk}`), "
            f"precisávamos garantir previsibilidade e baixo acoplamento ({evidence_summary}). "
            f"Ação: Adotamos {profile.chosen_approach.lower()}, descartando {profile.rejected_alternative.lower()}. "
            f"Resultado: Preservamos '{profile.invariant_protected}' com verificação determinística em testes e pre-flight."
        )
        defense = InterviewDefenseBlock(
            star_narrative=star_narrative,
            chosen_approach=profile.chosen_approach,
            rejected_alternative=profile.rejected_alternative,
            invariant_protected=profile.invariant_protected,
            follow_up_questions=list(profile.follow_ups),
        )
        qid = "STAFF-" + hashlib.sha256(clean_topic.encode("utf-8")).hexdigest()[:6].upper()
        quiz = StaffQuizQuestion(
            question_id=qid,
            prompt=quiz_prompt,
            expected_rubric=quiz_rubric,
            target_level="Senior/Staff",
        )

        return StaffBriefReport(
            topic=clean_topic,
            domain=effective_domain,
            risk_level=normalized_risk,
            depth=StaffMentorDepth.FULL_STAFF_DOSSIER,
            evidence_summary=evidence_summary,
            analogy=analogy,
            production_tips=tips,
            interview_defense=defense,
            quiz_challenge=quiz,
            context_source=context_source,
        )

    def _scan_target_facts(self, target_files: list[str]) -> _TargetFacts | None:
        """Parse confined target files and extract concrete structural facts (IMP-0068)."""
        files: list[str] = []
        classes: list[str] = []
        functions: list[str] = []
        biggest_function, biggest_loc = "", 0
        max_class, max_methods = "", 0
        broad_excepts = 0
        for raw_file in target_files[:5]:
            candidate = self._resolve_confined_file(raw_file)
            if candidate is None or candidate.suffix != ".py":
                continue
            try:
                tree = ast.parse(candidate.read_text(encoding="utf-8", errors="ignore"))
            except (OSError, SyntaxError):
                continue
            files.append(str(candidate.relative_to(self.workspace_root)).replace("\\", "/"))
            for node in tree.body:
                if isinstance(node, ast.ClassDef):
                    classes.append(node.name)
                    method_count = sum(
                        isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef))
                        for member in node.body
                    )
                    if method_count > max_methods:
                        max_class, max_methods = node.name, method_count
                elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    functions.append(node.name)
                    span = (node.end_lineno or node.lineno) - node.lineno + 1
                    if span > biggest_loc:
                        biggest_function, biggest_loc = node.name, span
            broad_excepts += sum(1 for node in ast.walk(tree) if _is_broad_handler(node))
        if not files:
            return None
        return _TargetFacts(
            files=tuple(files),
            classes=tuple(classes),
            functions=tuple(functions),
            biggest_function=biggest_function,
            biggest_function_loc=biggest_loc,
            max_class=max_class,
            max_class_methods=max_methods,
            broad_excepts=broad_excepts,
        )

    def _derive_analogy(
        self, profile: KnowledgeProfile, facts: _TargetFacts, domain: str
    ) -> LaymanAnalogyBlock:
        """Anchor the profile metaphor in the measured target structure (IMP-0068)."""
        class_part = (
            f"a classe {facts.max_class} concentra {facts.max_class_methods} métodos"
            if facts.max_class
            else "não há classes no alvo"
        )
        function_part = (
            f"a função {facts.biggest_function} ocupa {facts.biggest_function_loc} linhas"
            if facts.biggest_function
            else "nenhuma função de topo foi medida"
        )
        return LaymanAnalogyBlock(
            title=f"{profile.analogy.title} — medido em {domain}",
            everyday_analogy=(
                f"{profile.analogy.everyday_analogy} No alvo real: {class_part} e {function_part}."
            ),
            code_bridge=(
                f"Em código: {', '.join(facts.files)}; {facts.broad_excepts} bloco(s) de "
                "exceção ampla detectados. Trate esses pontos concretos antes de generalizar."
            ),
        )

    def _derive_tips(
        self, profile: KnowledgeProfile, facts: _TargetFacts
    ) -> list[ProductionTipBlock]:
        """Build tips from measured facts; never silently reuse the template."""
        tips: list[ProductionTipBlock] = []
        if facts.biggest_function and facts.biggest_function_loc > 120:
            tips.append(
                ProductionTipBlock(
                    title=f"Função {facts.biggest_function} com {facts.biggest_function_loc} LOC",
                    deep_explanation=(
                        "Funções longas misturam orquestração, efeitos e decisão, "
                        "dificultando testes por unidade."
                    ),
                    production_trick=(
                        "Extraia por fase com testes de caracterização antes do move "
                        "(padrão IMP-0070)."
                    ),
                    pitfall_to_avoid=(
                        "Decompor sem oráculo comportamental gera regressão silenciosa."
                    ),
                )
            )
        if facts.broad_excepts:
            tips.append(
                ProductionTipBlock(
                    title=f"{facts.broad_excepts} exceção(ões) ampla(s) no alvo",
                    deep_explanation=(
                        "except Exception/BaseException captura falhas de programação e "
                        "de infraestrutura no mesmo fluxo."
                    ),
                    production_trick=(
                        "Estreite para as exceções esperadas e registre o resto com "
                        "fallback explícito."
                    ),
                    pitfall_to_avoid=(
                        "Suprimir erros silenciosamente esconde timeout, I/O e dependência ausente."
                    ),
                )
            )
        if facts.max_class and facts.max_class_methods > 15:
            tips.append(
                ProductionTipBlock(
                    title=f"Classe {facts.max_class} com {facts.max_class_methods} métodos",
                    deep_explanation=(
                        "Classes grandes concentram responsabilidades e ampliam o blast "
                        "radius de mudanças."
                    ),
                    production_trick=(
                        "Separe domínios coesos (mixins/registry) e trave um orçamento "
                        "estrutural em teste."
                    ),
                    pitfall_to_avoid=(
                        "Continuar adicionando métodos ao god object 'porque já está lá'."
                    ),
                )
            )
        tips.append(
            ProductionTipBlock(
                title=(
                    f"Mapa do alvo: {len(facts.classes)} classe(s), "
                    f"{len(facts.functions)} função(ões)"
                ),
                deep_explanation=(
                    f"Medido em {', '.join(facts.files)}; maior função "
                    f"{facts.biggest_function or 'n/a'} ({facts.biggest_function_loc} LOC)."
                ),
                production_trick=(
                    "Priorize símbolos de maior impacto e congele contratos públicos "
                    "com _FrozenDTO."
                ),
                pitfall_to_avoid="Tratar todos os símbolos como iguais sem medir impacto.",
            )
        )
        if len(tips) == 1:
            tips.append(
                ProductionTipBlock(
                    title="Contratos congelados no alvo",
                    deep_explanation=(
                        f"{len(facts.classes)} classe(s) e {len(facts.functions)} função(ões) "
                        f"de topo medidas em {', '.join(facts.files)}."
                    ),
                    production_trick=(
                        "Exponha o que é público e mantenha o resto privado com "
                        "_FrozenDTO nos contratos."
                    ),
                    pitfall_to_avoid="Expor tipos mutáveis na borda pública do módulo.",
                )
            )
        return tips

    def _derive_quiz(self, profile: KnowledgeProfile, facts: _TargetFacts) -> tuple[str, list[str]]:
        """Anchor the Active Recall question in the most concentrated target symbol."""
        focus = facts.biggest_function or (facts.classes[0] if facts.classes else "o módulo")
        prompt = (
            f"No alvo {', '.join(facts.files)}, {focus} é o ponto mais concentrado. "
            "Como você o decomporia preservando o comportamento observável, e que "
            "evidência usaria para provar a equivalência?"
        )
        rubric = [
            "Caracterização antes do move (golden/contract tests)",
            "Separação de responsabilidades por fase ou domínio",
            *profile.quiz_rubric[:2],
        ]
        return prompt, rubric

    def evaluate_quiz_answer(
        self,
        question: StaffQuizQuestion,
        user_answer: str,
    ) -> StaffQuizFeedback:
        """Evaluate an active-recall answer against Senior/Staff rubric and Staff signals."""
        cleaned = " ".join(user_answer.split()).strip()
        lowered = cleaned.lower()
        polished = (
            f"Em nível {question.target_level}, eu estruturaria assim: abordaria {', '.join(question.expected_rubric)}, "
            "explicitando o trade-off arquitetural, o blast radius nos consumidores e o mecanismo de rollback/observabilidade."
        )

        if not cleaned or len(cleaned) < 12:
            return StaffQuizFeedback(
                question_id=question.question_id,
                score_out_of_10=0.0,
                passed_staff_bar=False,
                strengths=[],
                gaps_for_staff=[
                    "Resposta ausente ou curta demais para sustentar defesa técnica em banca Senior/Staff.",
                    f"Conceitos-chave esperados não cobertos: {', '.join(question.expected_rubric)}.",
                ],
                polished_answer=polished,
            )

        rubric_hits = [kw for kw in question.expected_rubric if kw.lower() in lowered]
        rubric_misses = [kw for kw in question.expected_rubric if kw.lower() not in lowered]
        staff_hits = [desc for needle, desc in _STAFF_CALIBRATION_SIGNALS if needle in lowered]

        rubric_ratio = len(rubric_hits) / max(len(question.expected_rubric), 1)
        staff_bonus = min(3.0, len(staff_hits) * 1.0)
        length_bonus = 1.0 if len(cleaned) >= 45 else 0.0
        raw_score = min(10.0, round(rubric_ratio * 6.0 + staff_bonus + length_bonus, 1))

        strengths: list[str] = []
        if rubric_hits:
            strengths.append(f"Cobriu conceitos essenciais do tema: {', '.join(rubric_hits)}.")
        strengths.extend(staff_hits)

        gaps: list[str] = []
        if rubric_misses:
            gaps.append(f"Faltou conectar explicitamente: {', '.join(rubric_misses)}.")
        if not staff_hits:
            gaps.append(
                "Faltaram sinais de calibragem Staff (trade-off, blast radius, rollback ou observabilidade)."
            )

        # IMP-0051 / ADR-045: semantic entailment layer — can only raise the score and
        # enrich feedback; a deterministic verdict is never downgraded by the model.
        semantic_score = raw_score
        if self.router is not None:
            try:
                verdict = self.router.engine.decide_noul(
                    state=f"PERGUNTA: {question.prompt}\nRESPOSTA: {cleaned}",
                    hypothesis=(
                        "A resposta cobre adequadamente os critérios esperados: "
                        f"{', '.join(question.expected_rubric)}."
                    ),
                    instructions="Avalie se a resposta cobre os critérios da rubrica.",
                )
                if verdict.decision and verdict.probability >= 0.7:
                    semantic_score = min(10.0, raw_score + verdict.probability * 2.0)
                    strengths.append(
                        f"Camada semântica ({verdict.engine_name}) confirmou cobertura dos "
                        f"critérios (p={verdict.probability:.2f})."
                    )
                elif not verdict.decision and verdict.probability >= 0.7:
                    gaps.append(
                        f"Camada semântica ({verdict.engine_name}) não encontrou cobertura "
                        f"plena dos critérios (p={verdict.probability:.2f})."
                    )
            except (RuntimeError, ValueError, TypeError, OSError, AttributeError):
                pass  # semantic layer is best-effort only

        return StaffQuizFeedback(
            question_id=question.question_id,
            score_out_of_10=round(semantic_score, 1),
            passed_staff_bar=semantic_score >= 7.0,
            strengths=strengths,
            gaps_for_staff=gaps,
            polished_answer=polished,
        )

    def format_compact_hook_tag(self, report: StaffBriefReport) -> str:
        """Build a compact single-token tag safe for the <= 300 char PreInvocation budget."""
        if report.depth == StaffMentorDepth.QUICK_TIP:
            return "MENTOR:TIP"
        quiz_flag = 1 if report.quiz_challenge is not None else 0
        return f"MENTOR:FULL(tips={len(report.production_tips)},q={quiz_flag})"

    def format_markdown(self, report: StaffBriefReport) -> str:
        """Render the adaptive Staff Tech Lead & Mentor report in structured markdown."""
        if report.depth == StaffMentorDepth.QUICK_TIP:
            tip = report.production_tips[0]
            return "\n".join(
                [
                    f"💡 **[MACETE RÁPIDO — {tip.title}]**",
                    f"- **Dica Prática**: {tip.production_trick}",
                    f"- **Armadilha a Evitar**: {tip.pitfall_to_avoid}",
                ]
            )

        lines = [
            f"🧭 **[STAFF TECH LEAD & MENTOR — `{report.domain.upper()}` | Risco `{report.risk_level}`]**",
            f"- **Tema**: {report.topic}",
            f"- **Evidências do Workspace**: {report.evidence_summary}",
        ]

        if report.analogy is not None:
            lines.extend(
                [
                    "",
                    f"### 🎓 Camada 1 — Analogia para Leigos: {report.analogy.title}",
                    f"- **Analogia**: {report.analogy.everyday_analogy}",
                    f"- **Ponte para o Código**: {report.analogy.code_bridge}",
                ]
            )

        lines.extend(["", "### 🔬 Camada 2 — Raio-X Técnico & Macetes de Produção"])
        for idx, tip in enumerate(report.production_tips, start=1):
            lines.extend(
                [
                    f"{idx}. **{tip.title}**",
                    f"   - *Por baixo dos panos*: {tip.deep_explanation}",
                    f"   - *Macete de Produção*: {tip.production_trick}",
                    f"   - *Armadilha a evitar*: {tip.pitfall_to_avoid}",
                ]
            )

        if report.interview_defense is not None:
            defense = report.interview_defense
            lines.extend(
                [
                    "",
                    "### 🎯 Camada 3 — Defesa em Entrevista (Senior/Staff)",
                    f"- **Resposta STAR**: {defense.star_narrative}",
                    f"- **Abordagem Escolhida**: {defense.chosen_approach}",
                    f"- **Alternativa Rejeitada**: {defense.rejected_alternative}",
                    f"- **Invariante Protegida**: {defense.invariant_protected}",
                    "- **Perguntas Venenosas (Follow-up de Entrevistador)**:",
                ]
            )
            for fq in defense.follow_up_questions:
                lines.append(f"  - {fq}")

        if report.quiz_challenge is not None:
            lines.extend(
                [
                    "",
                    f"### 🧪 Banca Simulada Opcional (`{report.quiz_challenge.question_id}`)",
                    f"- **Pergunta**: {report.quiz_challenge.prompt}",
                    f"- **Critérios Staff**: {', '.join(report.quiz_challenge.expected_rubric)}",
                ]
            )

        return "\n".join(lines)

    def _collect_workspace_evidence(
        self,
        target_files: list[str],
        dialectical_result: DialecticalLoopResult | None,
        adversarial_verdict: AdversarialVerdict | None,
    ) -> str:
        """Inspect confined workspace AST/BlastRadius and dialectical verdict safely."""
        parts: list[str] = []
        valid_rel_files: list[str] = []
        total_symbols = 0

        if target_files and self.workspace_root.exists():
            indexer = CachedASTCodebaseIndexer(root_path=self.workspace_root)
            for raw_file in target_files[:5]:
                candidate = self._resolve_confined_file(raw_file)
                if candidate is not None and candidate.suffix == ".py":
                    rel = str(candidate.relative_to(self.workspace_root)).replace("\\", "/")
                    valid_rel_files.append(rel)
                    try:
                        total_symbols += len(indexer.index_file(candidate))
                    except Exception:  # noqa: BLE001, S112
                        continue

        if valid_rel_files:
            parts.append(f"{len(valid_rel_files)} arquivo(s) Python ({total_symbols} símbolos AST)")
            try:
                analyzer = BlastRadiusAnalyzer(workspace_root=self.workspace_root)
                blast = analyzer.analyze_files(valid_rel_files, max_depth=2)
                parts.append(
                    f"blast_radius={blast.total_impacted_files} arq/{blast.total_impacted_symbols} símb"
                )
            except Exception as exc:  # noqa: BLE001
                parts.append(f"blast_radius=fallback({type(exc).__name__})")
        elif target_files:
            parts.append(f"{len(target_files)} alvo(s) conceituais (sem arquivo em disco)")

        verdict = (
            dialectical_result.verdict if dialectical_result is not None else adversarial_verdict
        )
        if verdict is not None and not verdict.bypassed:
            parts.append(f"dialectic={verdict.status.value}(chaos={len(verdict.chaos_matrix)})")

        return "; ".join(parts) if parts else "análise contextual de arquitetura"

    def _resolve_confined_file(self, raw_file: str) -> Path | None:
        """Resolve an existing file strictly inside workspace_root without raising."""
        if not raw_file or "\x00" in raw_file:
            return None
        try:
            candidate = Path(raw_file)
            resolved = (
                candidate.resolve()
                if candidate.is_absolute()
                else (self.workspace_root / candidate).resolve()
            )
            resolved.relative_to(self.workspace_root)
        except (OSError, ValueError):
            return None
        return resolved if resolved.is_file() else None


def format_report_payload(
    report: StaffBriefReport,
    quiz_feedback: StaffQuizFeedback | None = None,
) -> dict[str, Any]:
    """Serialize StaffBriefReport with optional quiz feedback into a plain dict."""
    payload = report.model_dump()
    if quiz_feedback is not None:
        payload["quiz_feedback"] = quiz_feedback.model_dump()
    return payload
