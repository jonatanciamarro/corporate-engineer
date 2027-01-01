# Guia Detalhado para Agentes de IA — Corporate Engineer

> **LEITURA OBRIGATÓRIA (ANTES DE QUALQUER COISA NA FASE 0)**
> Este documento deve ser lido **antes de qualquer ação** do agente, **antes da Fase 0**, antes de planejar, entrevistar, editar código, rodar comandos ou chamar ferramentas.
> Ordem mínima de boot: **ler este guia → ler `state.md` → ler `AGENTS.md` → só então iniciar Fase 0**.

---

## 0) Regra de operação padrão: automático e proativo

Este projeto foi desenhado para funcionar com **automação por padrão**. O agente não deve depender de "lembrar" manualmente cada guarda: os hooks, gates, auditorias, MCP e registries existem para manter o fluxo conectado.

**Padrão esperado (default):**
- **Conectado**: módulos novos/alterados devem estar ligados à cadeia real (DTO → export → CLI → prompt/refiner quando aplicável → wiring audit → disparo vivo por hook/MCP/workflow).
- **Automático**: hooks de sessão/ferramenta/encerramento disparam sozinhos no harness; pre-flight, secret scan, wiring e contratos têm comandos/auditorias próprias.
- **Proativo**: o agente deve antecipar risco (blast radius, dialética, gates, TDD, rollback) e usar as ferramentas do projeto antes de agir.
- **Fail-closed**: na dúvida, bloquear (segredo, gate sem aprovação, executor ausente, reachability quebrado, contrato violado) em vez de "passar em silêncio".
- **Sem teatro**: só declarar concluído com evidência real (testes/gates/relatórios/checkpoints).

Se algo não estiver conectado automaticamente, tratar como defeito de integração (não como "normal") e registrar/ corrigir conforme governança.

---

## 1) O que é este projeto

O `corporate-engineer` é um framework Python (3.10+, alvo 3.11) para engenharia de software assistida por agentes. Ele combina:

1. **Motores determinísticos** (`src/corporate_engineer/`) — AST/indexação, blast radius, mutation testing, secret scan, wiring/reality audit, eval/scorecard, MCP, System One, LoRA/prompt, telemetria.
2. **Orquestração de agentes** (`.agents/` + `orchestrator/`) — o **Corp-Pipeline**, uma FSM com checkpoints em disco, gates humanos, hooks de ciclo de vida e integração MCP.

**Regra de ouro**: nenhum módulo pode ficar "na prateleira". Toda implementação nova deve ser ligada à cadeia real. Módulo apenas de CLI deve ser declarado como `OFFLINE_TOOL` no allowlist com justificativa.

Fontes canônicas:
- Guia operacional (este arquivo): `docs/AI_AGENT_GUIDE.md`
- Regras do repositório: `AGENTS.md`
- Estado vivo da sessão: `state.md` (ler no início, atualizar no fim)
- Workflow executável: `.agents/workflows/pipeline.md`
- Skill do pipeline: `.agents/skills/corp-pipeline/SKILL.md`
- FSM canônica no código: `src/corporate_engineer/orchestrator/graph.py` (`PIPELINE_PHASES` / `PIPELINE_TRANSITIONS`)
- Registros: `.agents/orchestration/`
- ADRs: `docs/adr/`
- Backlog: `.agents/orchestration/improvement-backlog.md`

---

## 2) Inventário completo do projeto (o que existe)

> Inventário baseado na estrutura real do repositório. Use-o como mapa de descoberta antes de criar algo novo.

### 2.1 Módulos de código (motores) — `src/corporate_engineer/`

| Módulo | Responsabilidade principal |
|---|---|
| `cli/` | CLI modular (`python -m corporate_engineer.cli`), parser e subcomandos por domínio. |
| `orchestrator/` | FSM do pipeline, fases, entrega, adversarial, frontier advisor, staff mentor, swarm, sysinit, antecipador. |
| `quality/` | Secret scanner, wiring/reality/structure/contracts/phase-contract audits, gate runner, mutation, surgical runner, doctor, storage cleaner, spec scaffold. |
| `rag/` | Indexação AST, cache SHA-256, blast radius/grafo de impacto. |
| `eval/` | Scorecard semântico, holdout, AST self-healing fixer. |
| `mcp/` | MCP server/client/hub/circuit breaker/tool specs/handlers. |
| `system_one/` | Roteador heurístico/NLI ONNX, skill router, active learning, benchmark, calibração. |
| `lora/` | Geração/validação/exportação de dataset LoRA/JSONL. |
| `prompt/` | Context-aware prompt refiner. |
| `telemetry/` | Tracer/contexto e eventos de fallback. |
| `models/` | DTOs Pydantic v2 por domínio (superfície reexportada). |
| `git_utils.py` | Utilitários git. |

### 2.2 CLI — subcomandos registrados (`cli/parser.py`)

Total: **27 subcomandos**.

| Subcomando | Domínio | Uso principal |
|---|---|---|
| `run` | Orquestração | Executa o pipeline/FSM real (ou dry-run) com gates/checkpoints. |
| `index` | RAG | Indexa AST/símbolos do código. |
| `audit` | Qualidade | Pre-flight/wiring/contracts/phases/reality/structure (conforme flags). |
| `dag` | Orquestração | Exporta FSM/checkpoints em Mermaid/JSON. |
| `mcp` | MCP | Ping/list-tools/call/serve para MCP. |
| `pr` | Entrega | Fluxos de PR/entrega. |
| `eval` | RAG/Eval | Scorecard semântico AST. |
| `blast-radius` | RAG | Impacto reverso/dependências afetadas. |
| `telemetry` | Telemetria | Inspeção/export de traces/eventos. |
| `test-surgical` | Qualidade | Planeja/roda testes afetados pelo diff/blast radius. |
| `decide` | System One | Decisão/roteamento determinístico. |
| `dataset` | System One/LoRA | Geração/extração de dataset. |
| `fix` | Eval/Qualidade | Auto-remediação AST conservadora. |
| `clean` | Qualidade | Limpeza segura de caches/storage. |
| `doctor` | Qualidade | Diagnóstico/auto-reparo seguro do ambiente. |
| `benchmark` | System One | Benchmark do roteador/modelos. |
| `swarm` | Orquestração | Execução/consenso multi-perspectiva. |
| `prompt` | Prompt | Refino contextual de prompt. |
| `lora` | LoRA | Fluxos de dataset/treino/exportação LoRA. |
| `anticipate` | Orquestração | Antecipação de escopo/risco. |
| `dialectic` | Orquestração | Red Team + Transcendence + Re-Verify. |
| `staff-brief` | Mentor | Brief pedagógico Staff+ (com quiz opcional). |
| `gate-advise` | Gates | Parecer Frontier Advisor para Gate 1/2. |
| `eval-holdout` | Eval | Holdout/calibração reprodutível. |
| `eval-drift` | Eval | Drift vs baseline ADR. |
| `spec-scaffold` | Qualidade/Spec | Scaffold de spec SDD. |
| `sysinit` | Boot/Diagnóstico | Wake-up universal multi-harness com sondas reais. |

> Para flags exatas da sua versão: ` .venv\Scripts\python -m corporate_engineer.cli <subcomando> --help`

### 2.3 MCP Server — ferramentas expostas (`mcp/tool_specs.py`)

Total: **28 tools MCP** (read-only por padrão; mutação só onde explicitamente permitido).

| Tool MCP | Mutável | Função |
|---|---:|---|
| `blast_radius` | não | Raio de impacto/dependências reversas e testes afetados. |
| `eval_scorecard` | não | Scorecard semântico EDD 5 eixos. |
| `audit_wiring` | não | Auditoria de auto-wiring/reachability. |
| `secret_scan` | não | Scan de segredos (findings mascarados). |
| `surgical_tests_plan` | não | Plano de testes cirúrgicos por diff/arquivos. |
| `ast_symbols` | não | Extração AST (classes/funções/calls). |
| `dialectic` | não | Loop dialético (1.5/1.6/1.7) + chaos matrix. |
| `staff_brief` | não | Brief Staff Mentor adaptativo. |
| `frontier_advise` | não | Parecer Gate 1/2 (o-que-voce-faria). |
| `env_doctor` | não | Diagnóstico read-only de ambiente. |
| `fix_auto` | sim (controlado) | Auto-fix AST conservador (requer permissão/mutação). |
| `pipeline_checkpoint` | não | FSM/fases/transições/Mermaid sem instanciar grafo. |
| `swarm_consensus` | não | Consenso multi-role (LLM ou fallback determinístico). |
| `quality_gate` | não | Gate rápido (secrets + wiring). |
| `hook_quality_gate` | não | Gate rápido em formato de decisão para hook. |
| `mutation_plan` | não | Lista pontos de mutação AST sem alterar código. |
| `hub_prune_tools` | não | Seleção/ranqueamento lexical de tools MCP. |
| `dataset_extract` | não | Gera dataset sintético System One (temp dir). |
| `skill_route` | não | Roteia prompt para skills DAILY/LIBRARY. |
| `active_learning_report` | não | Relatório read-only de decisões de baixa confiança. |
| `eval_holdout` | não | Avaliação holdout reprodutível. |
| `eval_drift` | não | Drift contra baseline ADR-062. |
| `calibration_report` | não | ECE/Brier/Platt/isotônica em pares (prob,label). |
| `sysinit_probe` | não | Probes de wake-up multi-harness read-only. |
| `reality_audit` | não | Auditoria anti-teatro (REAL/PROXY/NOOP). |
| `phase_contract` | não | Auditoria do contrato de ordem de fases/gates. |
| `contracts_audit` | não | Contratos de governança (branch/commit/PR/state/ADR/registries). |
| `structure_audit` | não | Orçamento estrutural com ratchet (LOC/métodos). |

### 2.4 Hooks de ciclo de vida (automação no harness) — `.agents/hooks.json`

Hooks configurados (todos habilitados): **5**.

| Evento | Script | Função | Efeito |
|---|---|---|---|
| `SessionStart` | `orchestration/hooks/run_hook.py session_start` | Boot de sessão | Injeta/valida contexto inicial. |
| `PreInvocation` | `... proactive_advisor` | Inteligência proativa | Gera orientação antes da execução (refiner/risco/roteamento/pipeline preview). |
| `PreToolUse` (`write_file\|edit_file\|run_command\|bash`) | `... pre_tool_security_guard` | Guarda de segurança | Bloqueia ações perigosas (ex.: segredos/padrões proibidos) fail-closed. |
| `PostToolUse` (`write_file\|edit_file`) | `... post_tool_auto_healer` | Auto-correção local | Aplica healing/normalizações pós-edição quando aplicável. |
| `Stop` | `... session_turnover_gate` | Gate de encerramento | Verifica turnover/pendências (ex.: state/entrega) antes de concluir. |

**Observação**: os comandos dos hooks têm fallback de runtime (`.venv`, `python3`, `python`, `py`) para resiliência cross-harness.

### 2.5 Scripts de hooks/orquestração — `.agents/orchestration/hooks/`

| Script | Papel |
|---|---|
| `run_hook.py` | Dispatcher de hooks. |
| `session_start.py` | Lógica do SessionStart. |
| `proactive_advisor.py` | Advisor proativo (PreInvocation). |
| `pre_tool_security_guard.py` | Guardrail de segurança pré-tool. |
| `post_tool_auto_healer.py` | Auto-healing pós-edição. |
| `session_turnover_gate.py` | Gate de turnover no Stop. |
| `harness_hook.py` | Adaptação multi-harness (Claude/Codex/OpenCode etc.). |
| `pr_link_generator.py` | Utilitário offline explícito para link/estado de PR (não hook automático; usar no Gate 2). |

### 2.6 Skills ativas — `.agents/skills/`

Total: **23 skills**.

`agent-sort`, `agentic-engineering`, `api-design`, `architecture-decision-records`, `content-hash-cache-pattern`, `conventional-commit-review`, `corp-pipeline`, `ecc-guide`, `grill-me_v2`, `mcp-server-patterns`, `o-que-voce-faria`, `orch-add-feature`, `orch-change-feature`, `orch-fix-defect`, `orch-refine-code`, `plan_v2`, `python-patterns`, `python-testing`, `security-review`, `security-scan`, `staff-mentor`, `tdd-workflow`, `verification-loop`.

### 2.7 Agentes especializados — `.agents/agents/`

Total: **11 agentes**.

`architect`, `build-error-resolver`, `code-reviewer`, `frontier-staff-advisor`, `planner`, `python-reviewer`, `rag-pipeline-reviewer`, `refactor-cleaner`, `security-reviewer`, `staff-tech-lead-mentor`, `tdd-guide`.

### 2.8 Workflows — `.agents/workflows/`

Total: **17 workflows**.

`build-fix.md`, `checkpoint.md`, `ecc-guide.md`, `feature-dev.md`, `orch-add-feature.md`, `orch-fix-defect.md`, `orch-refine-code.md`, `pipeline.md`, `plan.md`, `preflight.md`, `python-review.md`, `quality-gate.md`, `refactor-clean.md`, `review.md`, `security-scan.md`, `sysinit.md`, `test-coverage.md`, `update-docs.md`.

### 2.9 Registros de orquestração (fonte canônica) — `.agents/orchestration/`

- `capability-registry.md` — capacidades do sistema.
- `agent-registry.md` — agentes e papéis.
- `skills-registry.md` — skills e curadoria/uso.
- `workflow-registry.md` — workflows disponíveis.
- `tool-registry.md` — ferramentas/CLIs/automações.
- `integration-registry.md` — integrações/harnesses.
- `improvement-backlog.md` — backlog IMP-XXXX.
- `structural-budget-baseline.json` — baseline de orçamento estrutural.

### 2.10 Scripts corporativos do pipeline — `.agents/skills/corp-pipeline/scripts/`

| Script | Função |
|---|---|
| `secret_scanner.py` | Scanner de segredos hardcoded (alta confiança). |
| `stack_detector.py` | Detecta stack e comandos de test/lint/typecheck. |
| `pr_automator.py` | Branch + commit convencional + push + PR (automação Gate 2). |

### 2.11 Integrações/harness e pontos de conexão

- `opencode.json` / `.opencode/plugins/` — integração OpenCode + plugin de lifecycle.
- `.mcp.json` — configuração MCP (`corporate-engineer` via launcher).
- `.claude/settings.json` — hooks/adaptação Claude Code.
- `.codex/` (`config.toml`, hooks) — adaptação Codex.
- `AGENTS.md`, `CLAUDE.md`, `GEMINI.md` — instruções por ambiente/agente.
- `.agents/plugins/corporate-engineer/` — launcher/plugin MCP.

### 2.12 Governança e artefatos operacionais

- `docs/adr/` — decisões arquiteturais.
- `docs/specs/` — specs SDD versionadas.
- `docs/pull_requests/` — corpos de PR.
- `docs/standards/` — padrões (ex.: taxonomia *DD).
- `docs/RUNBOOK.md` — operação/recuperação.
- `state.md` — estado vivo da sessão.
- `.checkpoints/` — checkpoints da FSM.

---

## 3) Mapa rápido por caminho

| Caminho | Função |
|---|---|
| `src/corporate_engineer/` | Código de produção (motores). |
| `src/corporate_engineer/cli/` | CLI modular e parser. |
| `src/corporate_engineer/orchestrator/` | FSM, fases, gates, adversarial, mentor, swarm, sysinit. |
| `src/corporate_engineer/quality/` | Gates/auditorias/scanners/mutation/doctor. |
| `src/corporate_engineer/rag/` | AST index + blast radius. |
| `src/corporate_engineer/mcp/` | MCP server/client/hub/specs/handlers. |
| `tests/` | Testes (pytest/hypothesis; marker `slow`). |
| `.agents/` | Skills, workflows, agents, hooks, registries, plugins. |
| `docs/` | ADRs, specs, PRs, padrões, runbook. |
| `state.md` | Continuidade de sessão. |

---

## 4) Modelo mental: como o agente deve operar

```mermaid
flowchart TD
    A[Ler AI_AGENT_GUIDE + state.md + AGENTS.md] --> B[Phase 0: Refiner + Contexto + o-que-voce-faria]
    B --> C[Phase 1: Discovery + Escopo + Plano + ADR/Spec]
    C --> D[1.5 Red Team]
    D --> E[1.6 Transcendence]
    E --> F[1.7 Re-Verify / Chaos Matrix]
    F -->|HARDEN_REQUIRED| E
    F -->|VERIFIED/BYPASSED| G{Gate 1 humano}
    G -->|DENY/REPROMPT| C
    G -->|CONFIRM| H[Phase 2: TDD RED]
    H --> I[Phase 3: Implement GREEN]
    I --> J[Phase 4: Pre-Flight/AUDIT]
    J -->|falhou| I
    J -->|passou| K{Gate 2 humano}
    K -->|DENY| I
    K -->|CONFIRM| L[Phase 5: Push + PR]
    L --> M[Phase 6: state.md + backlog]
```

### Princípios operacionais (não negociáveis)
- **Sempre entrar pelo Corp-Pipeline** (fases 0–6).
- **Ler este guia + `state.md` + `AGENTS.md` antes da Fase 0**.
- **Shift-Left TDD**: teste falhando antes da implementação.
- **Tipagem estrita + Pydantic v2** (PEP 8, Python 3.11 target).
- **Pre-flight obrigatório** antes de declarar entrega.
- **Sem mudanças arquiteturais não solicitadas**: registrar proposta `[CORP-PIPELINE / IMPROVEMENT DETECTED]` e só salvar no backlog com consentimento.
- **ADR para decisão arquitetural relevante** em `docs/adr/`.
- **Conventional Commits** (`feat:`, `fix:`, `refactor:`, etc.).
- **Push obrigatório antes de qualquer link/URL de PR** (nunca 404).
- **Sem teatro**: nunca afirmar `DELIVER` sem `RunExecutionReport`/evidência real.

---

## 5) FSM canônica (código)

Fonte única: `src/corporate_engineer/orchestrator/graph.py`.

**Fases (`PIPELINE_PHASES`)**:
`PLANNING → RED_TEAM → TRANSCENDENCE → REVERIFY → TDD → IMPLEMENT → AUDIT → DELIVER`

**Transições (`PIPELINE_TRANSITIONS`)**:
- `PLANNING -> RED_TEAM` (`step_plan(include_adversarial=True)`)
- `RED_TEAM -> TRANSCENDENCE` (`step_red_team`)
- `TRANSCENDENCE -> REVERIFY` (`step_transcend`)
- `REVERIFY -> TDD` (`step_reverify(VERIFIED/BYPASSED)`)
- `REVERIFY -> TRANSCENDENCE` (`step_reverify(HARDEN_REQUIRED)`)
- `TDD -> IMPLEMENT` (`step_tdd`)
- `IMPLEMENT -> AUDIT` (`step_implement`)
- `AUDIT -> DELIVER` (`step_audit(passed=True)`)
- `AUDIT -> IMPLEMENT` (`step_audit(passed=False)`)

> A "Fase 0" é o protocolo obrigatório de entrada (refiner + contexto + `o-que-voce-faria`) antes da FSM executável.

Exportar diagrama:
```powershell
.venv\Scripts\python -m corporate_engineer.cli dag
```

---

## 6) Fases detalhadas (o que fazer, entrada, saída, evidência)

### Fase 0 — Context Initialization (ordem obrigatória)

**Antes da Fase 0:** ler este guia (`docs/AI_AGENT_GUIDE.md`), depois `state.md`, depois `AGENTS.md`.

**Ordem exata da Fase 0:**
1. **0.a Prompt Refiner (primeiro)**  
   - Normaliza intenção, domínio, risco e módulos afetados.
   - Fontes: `ContextAwarePromptRefiner` / MCP `prompt` / tag `REF:` do PreInvocation.
2. **0.b Injeção de contexto**  
   - Ler `state.md` e `AGENTS.md`.
   - Rodar `sysinit` e/ou `doctor`.
   - Verificar `git status`, branch, restrições do workspace.
3. **0.c Diagnóstico `o-que-voce-faria`**  
   - Rodar `frontier-staff-advisor` / `frontier_advise` sobre **prompt original + prompt refinado + contexto injetado**.
   - Produzir diagnóstico Staff+ antes de planejar/perguntar.

**Comandos úteis**:
```powershell
.venv\Scripts\python -m corporate_engineer.cli sysinit --format markdown
.venv\Scripts\python -m corporate_engineer.cli doctor --fix
```

**Saída esperada**: intenção refinada, contexto real do repo, diagnóstico inicial de risco/abordagem.

---

### Fase 1 — Governança, Discovery, Escopo e Plano

#### 1.1 Capability Discovery & Routing
- Consultar `.agents/orchestration/` (capabilities, tools, agents, workflows, skills).
- Usar AST/impacto quando útil (`index`, `blast-radius`, `ast_symbols`).
- Escolher a menor combinação efetiva de agentes/skills.

#### 1.2 Escopo / Requisitos (`/grill-me_v2`)
- Se escopo ambíguo, nova feature ou mudança arquitetural: entrevista adaptativa (uma pergunta por vez, com opção recomendada).
- Extrair NFRs: latência, throughput, tolerância a falhas, telemetria, segurança.
- Gerar ADR quando aplicável: `docs/adr/ADR-<NUM>-<slug>.md`.
- **MEDIUM/HIGH**: critérios de aceite em Gherkin (`tests/features/*.feature`) para BDD/ATDD.

#### 1.3 Planejamento técnico (`/plan_v2`)
- Consumir ADR e produzir plano com:
  - Matriz de trade-offs (>= 2 abordagens).
  - Modelagem de ameaças (STRIDE/OWASP).
  - Rollback + análise de blast radius.
  - Contratos formais DTO (`_FrozenDTO` Pydantic v2).
  - **MEDIUM/HIGH**: spec SDD em `docs/specs/IMP-XXXX/{requirements,design,tasks}.md` com IDs `REQ-IMP-XXXX-NN`.

**Saídas**: ADR (quando houver), plano, critérios de aceite, trade-offs, ameaça/rollback, contratos.

---

### Fase 1.5 — Adversarial Red Team Attack (`RED_TEAM`)

**Objetivo**: atacar o plano antes de codar.

**Eixos (5)**: `CONCURRENCY`, `FAULT_TOLERANCE`, `PRIVILEGE_MCP`, `NETWORK_TIMEOUTS`, `DATA_INTEGRITY`.

**Comando**:
```powershell
.venv\Scripts\python -m corporate_engineer.cli dialectic --ticket <TICKET> --plan "<PLANO/TEXTO>"
```

**Saída**: `RedTeamAttackReport`.

---

### Fase 1.6 — Architecture Transcendence (`TRANSCENDENCE`)

**Objetivo**: endurecer o plano para neutralizar achados.

**Ações típicas**: invariantes estruturais, contratos imutáveis (`frozen=True`), `RLock` onde houver estado compartilhado, `CircuitBreaker`, sandbox/validação de path, isolamento de segredos, validação de entrada.

**Saída**: `TranscendencePlan`.

---

### Fase 1.7 — Re-Verification & Chaos Matrix (`REVERIFY`)

**Objetivo**: provar que o plano endurecido fecha as falhas; bloquear se não fechar.

**Saída**: `AdversarialVerdict` (`VERIFIED` / `HARDEN_REQUIRED` etc.) + `ChaosTestCase[]`.

**Regra**: em modo estrito, `HARDEN_REQUIRED` bloqueia avanço para TDD.

---

### Gate 1 — Aprovação humana (obrigatória)

**Quando**: após `REVERIFY` não bloqueante, antes de TDD/implementação.

**Apresentar**: ADR/plano, spec SDD (se houver), achados Red Team + transcendence + chaos matrix, parecer `frontier-staff-advisor` (`CONFIRM`/`DENY`/`REPROMPT`) e resumo do `staff-mentor`.

**Regra**: sem confirmação humana, não avançar para Fase 2.

---

### Fase 2 — Shift-Left TDD (RED)

1. Detectar stack (quando aplicável): `python .agents/skills/corp-pipeline/scripts/stack_detector.py`
2. Escrever testes unitários/integração e caos da Fase 1.7.
3. **MEDIUM/HIGH**: `.feature` em `tests/features/` + steps em `tests/step_defs/` (`pytest-bdd`).
4. Rodar e observar **RED** pelo motivo esperado.

**Regra FSM**: `step_tdd` só avança para `IMPLEMENT` com RED observado (ou simulação dry-run).

---

### Fase 3 — Implementação Cirúrgica (GREEN)

1. Implementar o mínimo necessário.
2. Rodar testes alvo até GREEN.
3. Auto-recuperação cirúrgica (teto **3 tentativas**): lógica/imports → tipagem/contratos/mocks → ajuste fino.
4. Se falhar após 3 tentativas: parar, diagnosticar, pedir orientação.

---

### Fase 4 — Pre-Flight / Auditoria (AUDIT)

```powershell
.venv\Scripts\ruff check .
.venv\Scripts\ruff format --check .
.venv\Scripts\mypy .
.venv\Scripts\python .agents/skills/corp-pipeline/scripts/secret_scanner.py .
.venv\Scripts\python -m corporate_engineer.cli audit --wiring --strict
.venv\Scripts\pytest
```

Checks adicionais úteis:
```powershell
.venv\Scripts\python -m corporate_engineer.cli audit --contracts
.venv\Scripts\python -m corporate_engineer.cli audit --phases
.venv\Scripts\python -m corporate_engineer.cli audit --reality
.venv\Scripts\python -m corporate_engineer.cli test-surgical
```

**Regra**: AUDIT só vai para `DELIVER` com evidência de aprovação; senão retorna para `IMPLEMENT`.

---

### Gate 2 — Aprovação humana final (entrega)

**Apresentar**: diff resumido, resultados reais dos checks, riscos/blast radius/rollback, proposta de commit convencional, parecer do `frontier-staff-advisor`, brief do `staff-mentor`.

**Regra**: só entregar após confirmação humana.

---

### Fase 5 — Entrega Corporativa (DELIVER)

1. Commit atômico (Conventional Commit).
2. `git push -u origin <branch>` (**antes** de qualquer link de PR).
3. Criar PR (gh/automator) ou link quick-pull **somente após push bem-sucedido**.

Automação:
```powershell
python .agents/skills/corp-pipeline/scripts/pr_automator.py `
  --ticket-id "<TICKET_ID>" `
  --slug "<slug>" `
  --title "<conventional_commit_title>" `
  --body-file "docs/pull_requests/PR-<TICKET_ID>.md"
```

**Regras**: nunca commitar na `main`; nunca link de PR antes do push; nunca URL com risco de 404.

---

### Fase 6 — Melhoria Contínua & Turnover

1. Atualizar `state.md`.
2. Se houver melhoria fora do escopo, registrar `[CORP-PIPELINE / IMPROVEMENT DETECTED]`.
3. Salvar em `.agents/orchestration/improvement-backlog.md` **somente com consentimento explícito**.
4. Não implementar melhoria não solicitada.

---

## 7) Como executar o pipeline pela CLI (modo real)

```powershell
# Simulação (não muta código nem faz push)
.venv\Scripts\python -m corporate_engineer.cli run --ticket DEMO-101 --task "Descrever tarefa" --dry-run --format markdown

# Execução real (requer executor de código)
.venv\Scripts\python -m corporate_engineer.cli run --ticket IMP-XXXX --task "Descrever tarefa" --format markdown

# Execução real com gates interativos
.venv\Scripts\python -m corporate_engineer.cli run --ticket IMP-XXXX --task "Descrever tarefa" --interactive-gates --format markdown
```

Flags importantes: `--dry-run`, `--interactive-gates`, `--auto-approve-gates`, `--strict-audit/--no-strict-audit`, `--executor`, `--create-pr`, `--allow-web-auth`, `--max-turns`.

Reportar honestamente (`RunExecutionReport`): `status`, `final_phase`, `iterations`, `checkpoints_created`, `audit_passed`, `is_simulated`, `warnings`.

---

## 8) Cadeia de conexão obrigatória (anti-módulo órfão)

Para qualquer módulo/ferramenta nova, conectar os 6 elos (ou declarar `OFFLINE_TOOL` com justificativa):
1. Contrato Pydantic v2
2. Export em `__all__`
3. Subcomando/registro na CLI
4. Mapeamento no Prompt Refiner (quando aplicável)
5. Cobertura no `QualityGateRunner.run_wiring_audit()`
6. Disparo vivo (hook `.agents/hooks.json`, tool MCP, ou workflow `.agents/`)

Auditorias de suporte: `audit --wiring --strict`, `audit --reality`, `audit --contracts`, `audit --structure`, `audit --phases`.

---

## 9) Playbooks práticos

### A) Bugfix pontual
Ler guia+state+AGENTS → Fase 0 → reproduzir/blast radius → teste RED → fix mínimo GREEN → pre-flight → Gate 2 → push → PR → atualizar `state.md`.

### B) Feature/mudança arquitetural (MEDIUM/HIGH)
Ler guia+state+AGENTS → Fase 0 → grill-me_v2/ADR/plan_v2/spec/BDD → dialética 1.5-1.7 → Gate 1 → TDD RED → implementação GREEN → pre-flight → Gate 2 → push → PR → turnover.

### C) Refactor seguro
Baseline verde → blast radius → refatorar em passos pequenos → manter verde → pre-flight → Gate 2 → entrega.

---

## 10) Definition of Done (DoD)

- [ ] Este guia + `state.md` + `AGENTS.md` lidos antes da Fase 0.
- [ ] `state.md` atualizado no fim.
- [ ] Escopo/plano/risco claros (ADR/spec quando exigido).
- [ ] Evidência TDD (RED antes, GREEN depois).
- [ ] `ruff`, `mypy`, `secret_scanner`, `pytest`, `audit --wiring --strict` passaram (ou desvio justificado com evidência).
- [ ] Gates humanos respeitados.
- [ ] Commit convencional.
- [ ] Push no `origin` antes de qualquer link de PR.
- [ ] PR/link só após push bem-sucedido.
- [ ] Nenhum módulo órfão (wiring/reachability OK).

---

## 11) Armadilhas comuns

- Pular a leitura deste guia/`state.md`/`AGENTS.md`.
- Pular Fase 0 ou a ordem 0.a → 0.b → 0.c.
- Implementar antes do RED.
- Avançar sem Gate 1/Gate 2.
- Rodar live `run` sem executor (usar `--dry-run` ou configurar executor).
- Declarar PASS sem checks.
- Gerar link de PR antes do push (404).
- Commit direto na `main`.
- Criar módulo desconectado (quebra wiring/reachability).
- Mexer em mudança do usuário sem investigar.
- Aplicar melhoria não solicitada sem consentimento.

---

## 12) Glossário rápido

- **Corp-Pipeline**: protocolo padrão (fases 0–6 + dialética 1.5–1.7).
- **FSM**: máquina de estados do `AutonomousEngineeringGraph`.
- **Gate 1/2**: aprovações humanas antes de implementar / antes de entregar.
- **Red Team / Transcendence / Reverify**: ataque, endurecimento e reverificação do plano.
- **Chaos Matrix**: cenários de falha/caos para TDD.
- **Wiring/Reachability Audit**: prova de conexão real ponta a ponta.
- **`OFFLINE_TOOL`**: exceção explícita para ferramenta só-CLI.
- **Frontier Staff Advisor**: parecer `o-que-voce-faria` nos gates.
- **Staff Mentor**: brief pedagógico adaptativo.