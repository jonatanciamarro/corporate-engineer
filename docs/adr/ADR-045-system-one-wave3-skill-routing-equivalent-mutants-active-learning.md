# ADR-045: Sistema 1 Onda 3 — Roteamento Top-k de Skills, Filtro de Mutantes Equivalentes, Rubrica Semântica do Mentor & Active Learning

- **Status**: Proposed (Gate 1)
- **Data**: 2026-12-03
- **Ticket / Melhoria**: `IMP-0051` (Onda 3 do Sistema 1)
- **Autores**: Corp-Pipeline Master Orchestrator
- **Branch**: `feat/IMP-0051-s1-wave3-skill-routing-and-active-learning` (derivada de `origin/main` `08a6ba8`, pós-merge `PR #51`)
- **Escopo aprovado pelo usuário (grill-me)**: 4 frentes completas · exposição MCP + CLI · persistência JSONL fora do git

---

## 1. Contexto & Problema

Após as Ondas 1–2 (`IMP-0049`/`ADR-042`, `IMP-0050`/`ADR-043`), o Sistema 1 decide agentes, risco, commits, triagem de falhas, guards e poda — mas quatro frentes seguem determinísticas sem aprendizado incremental:

1. **Roteamento de skills**: as 22 skills `DAILY` (`.agents/skills/`) e 310 `LIBRARY` (`.agents/skills-library/`) são curadas estaticamente (`skills-registry.md`); não há seleção top-k guiada pelo prompt — o agente depende de memória/contexto para escolher a skill certa.
2. **Mutantes equivalentes**: o `ASTMutationEngine` executa todos os pontos varridos (`scan_mutation_points`), incluindo mutantes semanticamente equivalentes/dead-code que sempre sobrevivem e degradam o mutation score sem sinal real.
3. **Rubrica do mentor**: `StaffMentorEngine.evaluate_quiz_answer()` julga a resposta da Banca Simulada sem avaliação semântica de cobertura dos critérios.
4. **Active learning**: decisões de baixa confiança (`confidence < 0.65`) do Sistema 1 se perdem — não há coleta para retreino.

## 2. Requisitos Não-Funcionais & SLAs

- **Fast-Guard primeiro**: roteamento de skills resolve por interseção léxica em `< 2 ms`; Sistema 1 (ONNX) acionado apenas quando o top score léxico é `0` ou `semantic_rerank=True`.
- **Determinismo de testes**: nenhum componente novo depende de rede/modelo por padrão — engine é injetável e `None` preserva comportamento atual (padrão das ondas anteriores).
- **Zero escrita no workspace pelo active learning**: gravação exclusiva em `data/active_learning/` (fora do git); tools MCP read-only.
- **Retrocompatibilidade**: `MutationReport`/`MutationPoint`/`StaffMentorReport` recebem apenas campos com default; `ASTMutationEngine(router=None)` mantém o comportamento atual intacto.
- **6 elos (ADR-044)**: todo módulo novo nasce com disparo vivo (tool MCP ativa e/ou modo CLI) — o `RuntimeReachabilityAudit --strict` do pre-push reprova prateleira.

## 3. Decisão Arquitetural

### 3.1. Roteador Top-k de Skills (`system_one/skill_router.py`, `models.py`)

- `SkillRouteCandidate(_FrozenDTO)`: `name`, `bucket` (`DAILY`/`LIBRARY`), `description`, `path`, `score`, `engine_name`.
- `SkillRouteReport(_FrozenDTO)`: `prompt`, `candidates: list[SkillRouteCandidate]`, `total_indexed`, `engine_name`, `fallback_reason`.
- `SystemOneSkillRouter`: indexa frontmatter (`name`/`description`) dos `SKILL.md` dos dois diretórios; `route_top_k(prompt, k=3)`: fast-guard léxico por tokens → quando necessário, `engine.decide_choice` sobre os ~12 melhores candidatos léxicos; engine injetável (herdado de `SystemOneRouter`).
- Exposição: tool MCP `skill_route` + CLI `decide --mode skill-route`.

### 3.2. Filtro de Mutantes Equivalentes (`quality/mutation.py`, `models.py`)

- `ASTMutationEngine(router: SystemOneRouter | None = None)`: antes de executar, cada `MutationPoint` é julgado pelo Sistema 1 (`decide_noul`: "a mutação é semanticamente equivalente/dead code") com fallback conservador (`False` = executar).
- Pontos com equivalência ≥ `0.85` são **pulados**: `MutationReport.skipped_equivalent: int = 0` (novo campo com default) e o `mutation_score` passa a considerar apenas mutantes executados.
- Sem router, comportamento idêntico ao atual (zero risco de regressão).

### 3.3. Rubrica Semântica do Mentor (`orchestrator/staff_mentor.py`)

- `evaluate_quiz_answer()` ganha camada opcional: entailment Sistema 1 ("a resposta do usuário cobre o critério esperado") combinado ao matching atual; resultado nunca rebaixa um veredito determinístico de acerto — apenas melhora o feedback textual (`feedback` annota `engine_name`).

### 3.4. Active Learning (`system_one/active_learning.py`, `telemetry/`)

- `ActiveLearningSample(_FrozenDTO)`: `timestamp`, `decision_type`, `target`, `confidence`, `engine_name`, `fallback_reason`, `state_preview`.
- `SystemOneActiveLearningRecorder(threshold=0.65, output_path=data/active_learning/low_confidence.jsonl)`: `record()` append JSONL atômico por linha quando `confidence < threshold` (env `CORP_S1_CONFIDENCE_FLOOR`); falha de I/O nunca quebra a decisão (best-effort + `emit_fallback_event`).
- Acoplamento: `SystemOneRouter` aceita `learning_recorder` opcional e grava decisões de baixa confiança de `decide_choice`/`decide_noul`/`decide_score` (router é vivo via hooks — `LIVE_HOOK`).
- Exposição: CLI `dataset active-learning` (resumo/export p/ treino) + tool MCP `active_learning_report` (read-only).

### 3.5. Auto-Wiring (6 elos)

Módulos novos (`skill_router.py`, `active_learning.py`) nascem com: contrato Pydantic v2, `__all__`, registro CLI, mapeamento `PromptRefiner` (domínio `skills`), testes dedicados e tools MCP ativas — verificados pelo `audit --wiring --strict`.

---

## 4. Consequências & Riscos

- **Positivas**: capacidade de seleção de conhecimento em escala (22+310 skills), mutation score honesto (sem poluição de equivalentes), loop de retreino alimentado por uso real, mentor com feedback semântico.
- **Riscos & Mitigações**:
  - *Falso "equivalente" suprimindo mutante útil*: threshold alto (`0.85`) + fallback conservador + campo `skipped_equivalent` auditável no relatório.
  - *Escrita concorrente no JSONL*: append com lock por processo (`threading.Lock` de classe) e flush imediato; falha degrada para fallback event.
  - *Privacidade do state no JSONL*: grava apenas `state_preview` truncado (≤ 200 chars) com `CanonicalSecretScanner` aplicado antes de persistir.
  - *Latência no roteamento*: NLI apenas no fast-path incerto; índice de skills construído lazy com cache por instância.
