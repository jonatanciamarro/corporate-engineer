# PR-CORP-054 -- feat(system_one,quality,mentor): IMP-0051 -- Sistema 1 Onda 3: Roteamento de Skills, Mutantes Equivalentes, Rubrica Semântica & Active Learning (ADR-045)

> **Branch**: `feat/IMP-0051-s1-wave3-skill-routing-and-active-learning`
> **Base**: `main` (`08a6ba8`, pós-merge `PR #51`)
> **ADR**: `docs/adr/ADR-045-system-one-wave3-skill-routing-equivalent-mutants-active-learning.md`
> **Data**: `2026-12-03`
> **Pre-Flight**: `APPROVED (524/524 PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0051` (Onda 3 do Sistema 1) |
| Categoria | `TRANSCENDENCE` / `EFFICIENCY` / `QUALITY` |
| Título | Roteamento Top-k de Skills (`DAILY`/`LIBRARY`), Filtro de Mutantes Equivalentes, Rubrica Semântica do Mentor & Active Learning |
| ADR | `ADR-045` |
| Branch | `feat/IMP-0051-s1-wave3-skill-routing-and-active-learning` |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Pytest | PASS | `524 passed in 285.85s` (`.venv\Scripts\python.exe -m pytest -q`) -- `EXIT=0` |
| Ruff check / format | PASS | `All checks passed!` / `226 files already formatted` |
| Mypy | PASS | `0 issues` (`125 source files`) |
| Secret Scanner | PASS | `0 secrets` |
| Wiring + Reachability Strict | PASS | estático `55/55` + runtime `44` módulos (`24 LIVE_HOOK` + `12 LIVE_MCP` + `8 OFFLINE_TOOL`), zero CLI-only/orphan/stale |
| Dialética (Gate 1) | VERIFIED | `VULN-001` (concorrência) transcendida com `RLock` + DTOs imutáveis; residual `LOW` |

## 3. Resumo das Mudanças (delta sobre `origin/main` `08a6ba8`)

### 3.1. Roteamento Top-k de Skills (`system_one/skill_router.py`, `models.py`)

- `SystemOneSkillRouter`: indexa o frontmatter (`name`/`description`) dos `SKILL.md` de `.agents/skills/` (22 `DAILY`) e `.agents/skills-library/` (310 `LIBRARY`) com cache por instância — **332 skills** indexadas no repositório real.
- Fast-guard léxico (tokens de nome pesados 2×) resolve em `< 2 ms`; `decide_choice` do Sistema 1 acionado **somente** quando o score léxico máximo é `0`, sobre no máximo 12 candidatos (padrão híbrido `ADR-043`).
- DTOs `SkillRouteCandidate` / `SkillRouteReport`; scores carimbados no candidato com `engine_name` de origem.

### 3.2. Filtro de Mutantes Equivalentes (`quality/mutation.py`, `models.py`)

- `ASTMutationEngine(router=..., equivalence_threshold=0.85)`: cada `MutationPoint` é julgado (`decide_noul`) antes da execução; pontos com equivalência ≥ threshold são **pulados** e auditados em `MutationReport.skipped_equivalent` (novo campo com default).
- Fallback conservador: erro do julgamento ⇒ ponto é executado; sem router, comportamento idêntico ao atual (zero regressão).

### 3.3. Rubrica Semântica do Mentor (`orchestrator/staff_mentor.py`)

- `StaffMentorEngine(router=...)`: `evaluate_quiz_answer()` ganha camada de entailment ("a resposta cobre os critérios") que **só pode elevar** a nota determinística e enriquecer strengths/gaps com `engine_name` + probabilidade; falha do modelo é best-effort.

### 3.4. Active Learning (`system_one/active_learning.py`, `system_one/router.py`, `models.py`)

- `SystemOneActiveLearningRecorder(threshold=0.65 via CORP_S1_CONFIDENCE_FLOOR)`: persiste `ActiveLearningSample` em `data/active_learning/low_confidence.jsonl` (fora do git) — write sob `threading.Lock` de classe, `state_preview` truncado (≤ 200 chars) e **redigido** pelo `CanonicalSecretScanner`, I/O best-effort com `emit_fallback_event`.
- `SystemOneRouter(learning_recorder=...)` captura decisões sub-floor de `route_agent`/`assess_risk` (router é `LIVE_HOOK`); `summarize_active_learning()` agrega por engine/tipo.
- CHAOS (VULN-001): teste com 8 threads × 12 gravações concorrentes — **zero linha perdida, zero JSON corrompido**.

### 3.5. Disparo Vivo (6º elo, ADR-044) & CLI

- Tools MCP read-only: `skill_route` (top-k sobre o repositório real) e `active_learning_report` (resumo + últimas 5 amostras) — 18 tools no catálogo.
- CLI: `decide --mode skill-route` e `dataset active-learning` (texto/JSON).
- `ContextAwarePromptRefiner`: novo domínio `skills` (keywords + módulos); `system_one/__init__.py` exporta `SystemOneSkillRouter`, `SystemOneActiveLearningRecorder`, `summarize_active_learning`, `DEFAULT_CONFIDENCE_FLOOR`.
- `.gitignore`: `data/active_learning/`.

## 4. Invariantes Preservadas

1. **Fast-guard primeiro**: NLI só em incerteza real; roteamento puro-lexico determinístico quando `semantic_rerank=False`.
2. **Determinismo de testes**: engine/threshold/caminho injetáveis; `router=None` preserva comportamento legado em mutação e mentor.
3. **Zero-Trust**: masking de segredos antes de persistir; redação total do preview em caso de dúvida.
4. **Imutabilidade**: novos DTOs `_FrozenDTO`; `MutationReport` apenas ganhou campo com default.

## 5. Riscos & Mitigações

- *Falso "equivalente" suprimindo mutante útil*: threshold 0.85 + fallback conservador + `skipped_equivalent` auditável.
- *Escrita concorrente no JSONL*: lock de classe + flush imediato + chaos test de 96 gravações paralelas.
- *Privacidade*: preview truncado e redigido pelo scanner canônico.

## 6. Checklist de Entrega

- [x] ADR-045 versionado e Gate 1 aprovado (dialectic VERIFIED, residual LOW)
- [x] Shift-Left TDD: 14 testes novos (RED confirmado antes da implementação), incluindo chaos de concorrência
- [x] Pre-Flight completo: `524/524`, Ruff `0`, Format `0`, Mypy `0`, Secrets `0`, Strict wiring PASS
- [x] Invariante 9 (6 elos): módulos novos nascem com tool MCP + modo CLI + domínio no Refiner
- [x] Turnover: `IMP-0050`/`IMP-0052` → `VERIFIED` (PRs #50/#51 mergeados); `IMP-0051` → `IMPLEMENTED`
- [ ] Push da branch e criação do PR
