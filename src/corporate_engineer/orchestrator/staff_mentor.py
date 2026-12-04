"""
Staff Tech Lead & Mentor Engine (IMP-0045 / ADR-038).
Synthesizes adaptive pedagogical and Senior/Staff interview-defense briefs anchored in
workspace AST symbols, Blast Radius, and Red-Team/Transcendence invariants.
"""

from __future__ import annotations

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
class _KnowledgeProfile:
    """Data-driven pedagogical and Staff interview profile for a technical theme."""

    domain: str
    keywords: tuple[str, ...]
    analogy: LaymanAnalogyBlock
    tips: tuple[ProductionTipBlock, ...]
    chosen_approach: str
    rejected_alternative: str
    invariant_protected: str
    follow_ups: tuple[str, str]
    quiz_prompt: str
    quiz_rubric: tuple[str, ...]


_PROFILES: tuple[_KnowledgeProfile, ...] = (
    _KnowledgeProfile(
        domain="mcp",
        keywords=(
            "mcp",
            "circuitbreaker",
            "circuit breaker",
            "sse",
            "stdio",
            "json-rpc",
            "timeout",
        ),
        analogy=LaymanAnalogyBlock(
            title="Disjuntor Elétrico & Porteiro de Protocolo",
            everyday_analogy=(
                "Imagine o disjuntor do quadro de energia da sua casa: se um chuveiro entra em curto, "
                "o disjuntor desarma na hora para não queimar a fiação do prédio inteiro. Em APIs/MCP, "
                "quando um servidor externo trava, o Circuit Breaker corta a chamada rápido (fail-fast) "
                "em vez de deixar todas as requisições presas na fila."
            ),
            code_bridge=(
                "No cliente MCP/SSE, estados CLOSED/OPEN/HALF_OPEN combinados com timeouts explícitos e "
                "confinamento de caminho impedem que um endpoint lento ou malicioso congele ou vaze o servidor."
            ),
        ),
        tips=(
            ProductionTipBlock(
                title="Timeouts + Circuit Breaker antes de Retries cegos",
                deep_explanation=(
                    "Retries sem backoff nem Circuit Breaker multiplicam o tráfego em serviços já degradados "
                    "(retry storm), esgotando threads e file descriptors."
                ),
                production_trick=(
                    "Sempre defina timeout explícito de I/O, limite de retentativas com backoff e isole "
                    "cada conector por estado de circuito independente."
                ),
                pitfall_to_avoid=(
                    "Usar subprocess/HTTP sem timeout ou aceitar paths relativos não confinados em tools MCP."
                ),
            ),
            ProductionTipBlock(
                title="Menor Privilégio em Ferramentas MCP (allow_mutations=False)",
                deep_explanation=(
                    "Separar tools read-only de mutações impede que prompts ambíguos alterem arquivos ou "
                    "executem código fora do workspace confinado."
                ),
                production_trick=(
                    "Valide paths com resolve().relative_to(workspace_root) e bloqueie bytes nulos antes de abrir arquivos."
                ),
                pitfall_to_avoid=(
                    "Confiar em checagens de string como `'..' not in path` em vez de resolução canônica do Path."
                ),
            ),
        ),
        chosen_approach="Isolamento com timeout explícito, CircuitBreaker e confinamento estrito de caminho",
        rejected_alternative="Retries síncronos ilimitados sem estado de circuito ou checagem superficial de string",
        invariant_protected="Fail-fast previsível sem cascata de travamentos nem path traversal",
        follow_ups=(
            "Se o endpoint externo voltar intermitente no estado HALF_OPEN, como você evita um thundering herd de múltiplas threads testando ao mesmo tempo?",
            "Qual métrica ou alerta de telemetria prova em produção que o Circuit Breaker está protegendo o SLA sem gerar falsos positivos?",
        ),
        quiz_prompt=(
            "Por que um Circuit Breaker com fail-fast e confinamento de caminho supera um loop simples de retry "
            "ao integrar ferramentas MCP/SSE em produção?"
        ),
        quiz_rubric=("fail-fast", "timeout", "blast radius", "cascata"),
    ),
    _KnowledgeProfile(
        domain="orchestrator",
        keywords=(
            "thread",
            "rlock",
            "lock",
            "worker",
            "pool",
            "concorr",
            "race",
            "dag",
            "swarm",
            "rollback",
        ),
        analogy=LaymanAnalogyBlock(
            title="Cozinha com Comandas Individuais vs Balcão Único",
            everyday_analogy=(
                "Se três cozinheiros tentarem escrever ao mesmo tempo na mesma folha de papel rasurando os pedidos, "
                "os pratos saem errados. A solução é cada um trabalhar com uma cópia imutável da comanda e usar "
                "um semáforo (lock reentrante) apenas na hora de registrar o pedido pronto no quadro."
            ),
            code_bridge=(
                "Modelos Pydantic `_FrozenDTO` evitam mutação concorrente silenciosa, enquanto `RLock` protege "
                "somente as seções críticas compartilhadas com isolamento por worker."
            ),
        ),
        tips=(
            ProductionTipBlock(
                title="Imutabilidade (_FrozenDTO) elimina metade dos bugs de concorrência",
                deep_explanation=(
                    "Objetos mutáveis compartilhados entre threads criam race conditions difíceis de reproduzir; "
                    "`model_copy(update=...)` gera uma nova versão sem alterar referências em voo."
                ),
                production_trick=(
                    "Mantenha DTOs de entrada/saída congelados (`frozen=True`) e confine mutações controladas "
                    "a um único coordenador protegido por `threading.RLock`."
                ),
                pitfall_to_avoid=(
                    "Fazer monkeypatch em estado global (como `os.name`) ou mutar listas/dicts recebidos por referência."
                ),
            ),
            ProductionTipBlock(
                title="Degradação Graciosa & Rollback Atômico",
                deep_explanation=(
                    "Em pipelines multi-etapa ou paralelos, uma falha parcial não pode deixar arquivos corrompidos "
                    "nem engolir exceções silenciosamente."
                ),
                production_trick=(
                    "Modele estados explícitos de erro/skip (`SKIPPED`, `SIMULATED_NO_EXECUTOR`) em vez de retornar sucesso falso."
                ),
                pitfall_to_avoid=(
                    "Usar `except Exception: pass` escondendo falhas de timeout, I/O ou dependências ausentes."
                ),
            ),
        ),
        chosen_approach="Contratos imutáveis `_FrozenDTO` + sincronização reentrante (`RLock`) e estados explícitos",
        rejected_alternative="Estado mutável compartilhado in-place ou supressão silenciosa de falhas",
        invariant_protected="Integridade de estado sob concorrência e honestidade determinística de execução",
        follow_ups=(
            "Quando o custo de copiar DTOs imutáveis com `model_copy` passa a ser um gargalo, e como você mediria antes de otimizar?",
            "Como garantir que a ordem de aquisição de múltiplos locks nunca produza deadlock sob carga?",
        ),
        quiz_prompt=(
            "Como DTOs imutáveis (`_FrozenDTO`) e isolamento de estado evitam race conditions em pools concorrentes "
            "e qual o trade-off dessa escolha?"
        ),
        quiz_rubric=("imutab", "race", "trade-off", "lock"),
    ),
    _KnowledgeProfile(
        domain="rag",
        keywords=("ast", "blast", "radius", "cache", "sha", "index", "symbol", "grafo"),
        analogy=LaymanAnalogyBlock(
            title="Planta Hidráulica com Etiqueta de Lacração",
            everyday_analogy=(
                "Antes de quebrar uma parede, um engenheiro olha a planta para saber quais apartamentos ficam sem água "
                "(Blast Radius). E se a parede não mudou desde a última inspeção (hash SHA-256 igual), ele não precisa "
                "quebrar o reboco de novo para conferir."
            ),
            code_bridge=(
                "O `BlastRadiusAnalyzer` percorre o grafo reverso de chamadas/imports via AST, e o cache por hash "
                "SHA-256 de conteúdo invalida automaticamente apenas os arquivos que realmente mudaram."
            ),
        ),
        tips=(
            ProductionTipBlock(
                title="AST vence regex/substring em auditoria de código",
                deep_explanation=(
                    "Busca textual por substring gera falsos positivos em comentários e strings; a árvore sintática (AST) "
                    "enxerga imports, aliases e referências reais com precisão estrutural."
                ),
                production_trick=(
                    "Indexe cache pelo SHA-256 do conteúdo em vez do timestamp/caminho para manter determinismo em CI e branches."
                ),
                pitfall_to_avoid=(
                    "Confiar em `mtime` de arquivos em containers/CI onde o checkout redefine todas as datas de modificação."
                ),
            ),
            ProductionTipBlock(
                title="Testes Cirúrgicos orientados pelo Raio de Impacto",
                deep_explanation=(
                    "Cruzar `git diff` com o grafo reverso permite rodar primeiro os testes impactados (feedback em segundos) "
                    "antes da suíte global de regressão."
                ),
                production_trick=(
                    "Sempre tenha fallback determinístico para a suíte completa quando a mudança atingir modelos centrais (`models.py`)."
                ),
                pitfall_to_avoid=(
                    "Pular a regressão global após validar apenas testes unitários locais."
                ),
            ),
        ),
        chosen_approach="Análise estrutural via AST + cache endereçado por conteúdo (SHA-256)",
        rejected_alternative="Busca textual por regex/substring ou cache baseado em timestamp/caminho",
        invariant_protected="Zero falsos positivos por comentários e invalidação automática de cache",
        follow_ups=(
            "Como você trata imports dinâmicos (`importlib`) que não são visíveis estaticamente na AST?",
            "O que acontece com o tamanho do cache em monorepos de 50 mil arquivos e qual política de eviction você adotaria?",
        ),
        quiz_prompt=(
            "Por que invalidar cache de análise estática por hash SHA-256 de conteúdo e usar AST em vez de regex "
            "é superior em pipelines de CI/CD?"
        ),
        quiz_rubric=("sha", "ast", "determin", "falso"),
    ),
    _KnowledgeProfile(
        domain="quality",
        keywords=(
            "test",
            "tdd",
            "pytest",
            "wiring",
            "audit",
            "secret",
            "ruff",
            "mypy",
            "quality",
            "mentor",
        ),
        analogy=LaymanAnalogyBlock(
            title="Checklist Pré-Voo + Inspetor de Fiação",
            everyday_analogy=(
                "Um avião não decola só porque o motor ligou: existe um checklist pré-voo que confere combustível, "
                "sensores e se nenhum fio ficou solto no painel. Aqui, `pytest`, `ruff`, `mypy`, `secret_scanner` e "
                "`audit --wiring` garantem que nenhuma peça nova nasceu desconectada."
            ),
            code_bridge=(
                "Shift-Left TDD prova o erro antes da implementação (RED → GREEN), enquanto o `CapabilityWiringAuditor` "
                "verifica via AST que todo módulo em `src/` tem export, teste e conexão real."
            ),
        ),
        tips=(
            ProductionTipBlock(
                title="Injete dependências na borda (Boundary Injection) para testes limpos",
                deep_explanation=(
                    "Mutar variáveis globais de ambiente ou módulos da stdlib (`os.name`) contamina o runtime inteiro do "
                    "processo de teste (como `pathlib` e plugins do `pytest`)."
                ),
                production_trick=(
                    "Passe `os_name: str | None = None` ou objetos `Path`/`Clock` como parâmetros opcionais testáveis."
                ),
                pitfall_to_avoid=(
                    "Usar mocks excessivos que testam a implementação interna em vez do contrato observável."
                ),
            ),
            ProductionTipBlock(
                title="Auto-Wiring evita 'código zumbi' no repositório",
                deep_explanation=(
                    "Módulos criados sem exportação em `__all__`, sem registro em CLI/Refiner e sem teste dedicado viram "
                    "dívida técnica silenciosa."
                ),
                production_trick=(
                    "Rode `audit --strict --wiring` e o scanner de segredos antes de todo commit para zerar regressões."
                ),
                pitfall_to_avoid=(
                    "Aprovar PRs com módulos órfãos ou segredos mascarados apenas em logs."
                ),
            ),
        ),
        chosen_approach="Shift-Left TDD + Portões estáticos (`ruff`, `mypy`, `secret_scan`, `audit --wiring`)",
        rejected_alternative="Testar apenas após concluir todo o código ou ignorar verificação de wiring/tipos",
        invariant_protected="Contratos verificáveis, zero segredos expostos e zero módulos órfãos",
        follow_ups=(
            "Como evitar que uma suíte de testes Shift-Left fique acoplada demais à implementação e quebre a cada refatoração?",
            "Qual a diferença prática entre cobertura de linha (line coverage) e mutation testing para confiar em testes gerados por IA?",
        ),
        quiz_prompt=(
            "Qual é a diferença real entre testar um contrato na borda com injeção explícita versus mutar estado global, "
            "e por que o auto-wiring importa na escala de equipe?"
        ),
        quiz_rubric=("contrato", "inje", "global", "wiring"),
    ),
)

_FALLBACK_PROFILE = _PROFILES[-1]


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

        profile = self._select_profile(clean_topic, domain)
        effective_domain = (domain or profile.domain).strip().lower() or profile.domain
        evidence_summary = self._collect_workspace_evidence(
            target_files=target_files or [],
            dialectical_result=dialectical_result,
            adversarial_verdict=adversarial_verdict,
        )

        if normalized_risk not in _HIGH_DEPTH_RISKS:
            return StaffBriefReport(
                topic=clean_topic,
                domain=effective_domain,
                risk_level=normalized_risk,
                depth=StaffMentorDepth.QUICK_TIP,
                evidence_summary=evidence_summary,
                analogy=None,
                production_tips=[profile.tips[0]],
                interview_defense=None,
                quiz_challenge=None,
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
            prompt=profile.quiz_prompt,
            expected_rubric=list(profile.quiz_rubric),
            target_level="Senior/Staff",
        )

        return StaffBriefReport(
            topic=clean_topic,
            domain=effective_domain,
            risk_level=normalized_risk,
            depth=StaffMentorDepth.FULL_STAFF_DOSSIER,
            evidence_summary=evidence_summary,
            analogy=profile.analogy,
            production_tips=list(profile.tips),
            interview_defense=defense,
            quiz_challenge=quiz,
        )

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

    @staticmethod
    def _select_profile(topic: str, domain: str | None) -> _KnowledgeProfile:
        """Select the best matching pedagogical profile via topic keywords or explicit domain."""
        topic_lower = topic.lower()
        for profile in _PROFILES:
            if any(kw in topic_lower for kw in profile.keywords):
                return profile
        if domain:
            dom_lower = domain.strip().lower()
            for profile in _PROFILES:
                if profile.domain == dom_lower:
                    return profile
        return _FALLBACK_PROFILE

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
