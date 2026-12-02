# Estado Atual do Projeto (`state.md`)

> **Documento Vivo de Estado e Continuidade de Sessão**  
> *Este arquivo DEVE ser lido no início de cada sessão por qualquer agente e atualizado ao final de cada entrega para garantir transição suave e contexto perene.*

---

## 1. Visão Geral & Saúde do Projeto

| Métrica / Aspecto | Status Atual | Detalhes |
|---|---|---|
| **Projeto** | `corporate-engineer` | Framework Corporativo de Engenharia com Agentes AI & Orquestrador Corp-Pipeline |
| **Versão** | `0.1.0` | Python 3.10+ (Target: Python 3.11) |
| **Branch Ativa** | `feat/IMP-0048-environment-doctor-auto-remediation` | 🟢 Sincronizada com `origin/main` (`421b563`, pós-merge `PR #46` / `IMP-0047`); implementando `IMP-0048` / `ADR-041` |
| **Ambiente Local** | `.venv` (Python 3.11.9) | 🟢 Ambiente virtual ativo (`onnxruntime 1.32.0` carregando nativamente via `msvc-runtime` na `.venv` + `os.add_dll_directory`) |
| **Armazenamento Total** | 🟢 **85.5 GB Livres** | Workspace em sandbox Windows (`onnxruntime 1.32.0`, `tokenizers 0.23.3`, `numpy 2.4.6`, `msvc-runtime 14.44` na `.venv`; `node v24.15.0`) |
| **Testes (Pytest + Hypothesis)** | 🟢 **477/477 PASS** | `95.60s` via `.venv\Scripts\pytest -q` (`IMP-0046` + `IMP-0047` + `IMP-0048`) |
| **Linter & Formatação (Ruff)** | 🟢 **0 Erros** | Validação limpa com Ruff (208 arquivos formatados — `IMP-0048`) |
| **Tipagem Estática (Mypy)** | 🟢 **0 Erros** | 116 arquivos fonte validados estritamente (`IMP-0048`) |
| **Scanner de Segredos** | 🟢 **0 Vazamentos** | Validado por `.agents/skills/corp-pipeline/scripts/secret_scanner.py` e `CanonicalSecretScanner` |
| **Wiring & Scorecard EDD** | 🟢 **100% Wired** | `audit --wiring` (`52/52 PASS`); 9 ferramentas MCP read/audit (`blast_radius`, `eval_scorecard`, `audit_wiring`, `secret_scan`, `surgical_tests_plan`, `ast_symbols`, `dialectic`, `staff_brief`, `env_doctor`) |
| **Orquestrador Central** | 🟢 **Corp-Pipeline Always-On Ativo** | Pipeline completo (`0→1→1.5→1.6→1.7→Gate1→2→3→4→5/Gate2→6`) + `staff-mentor` + `Resolution-First` (`EnvironmentDoctor`) |
| **Registros de Capacidades** | 🟢 **7 Registros Canônicos** | `.agents/orchestration/` (`IMP-0001`–`IMP-0047` `VERIFIED`, `IMP-0048` `IMPLEMENTED`; curadoria `22 DAILY / 310 LIBRARY`) |
| **Lifecycle Hooks & MCP** | 🟢 **5 Hooks + Plugin MCP Workspace** | `.agents/hooks.json` (prioridade `.venv`, `5` hooks `rc=0`) & `.agents/plugins/corporate-engineer/` (`launch_mcp.mjs` + `launch_mcp.py` + `logo.svg`, `IMP-0047` ✅) |

---

## 2. O Que Foi Feito Recentemente (Últimas 3 Ondas + Onda Ativa)

📚 **Histórico Completo (`IMP-0001`–`IMP-0035` / `CORP-DISK-CLEANUP`)**: Arquivado em [docs/history/state_archive_v1.md](docs/history/state_archive_v1.md).

### Onda Ativa ✅ — `IMP-0048` / `ADR-041` (EnvironmentDoctor, Auto-Remediação em Escopo Seguro & Política Resolution-First) — **IMPLEMENTADO**:
- **Motor `EnvironmentDoctor` (`quality/doctor.py`, `telemetry/fallback.py`, `models.py`)**: loop fechado `Probe -> Remediate (SAFE_LOCAL) -> Re-Verify -> Circuit Breaker` (cache por workspace/interpretador), 4 novos DTOs congelados (`RemediationScope`, `DoctorCheckStatus`, `DoctorCheckResult`, `EnvironmentDoctorReport`), `AnticipationPlan.doctor_summary` e `register_windows_dll_directories()` (registrando `sys.prefix`, `Scripts`, `Library/bin` e `sys.base_prefix` sob `RLock`).
- **Desbloqueio Real do `onnxruntime` no Windows Sandbox (`pyproject.toml`, `system_one/nli_engine.py`)**: extra `[onnx]` atualizado com `msvc-runtime>=14.40; sys_platform == 'win32'`; `onnxruntime 1.32.0` agora carrega nativamente na `.venv` sem privilégios de Admin nem mutação de `System32`; `ONNXNLIDecisionEngine` suporta `position_ids` / `past_key_values.*` e detecta cabeças `CausalLM` não calibradas (`config.json` / `>1000` logits) com fallback explícito.
- **Auto-Wiring & Resolution-First (`anticipator.py`, `hooks_runner.py`, `cli/commands/quality.py`, `mcp/server.py`, `.agents/rules/`)**: subcomando `corporate-engineer doctor [--fix] [--no-cache]`, 9ª tool MCP read-only `env_doctor` (`mutating=False`), exportação em `__all__`, mapeamento em `ContextAwarePromptRefiner`, tag `ENV:...` em `PreInvocation` e diretriz `Proactive Resolution-First` em `corp-pipeline-orchestrator.md`.
- **TDD & Evidências**: [ADR-041](docs/adr/ADR-041-environment-doctor-and-resolution-first-auto-remediation.md), [PR-CORP-049](docs/pull_requests/PR-CORP-049.md), `tests/test_doctor.py` (6 testes Shift-Left TDD; **477/477 PASS**).

### Onda Concluída ✅ — `IMP-0047` / `ADR-040` (ONNX Padrão no Sistema 1, Wrapper MCP Cross-Platform & Zero Fallbacks Silenciosos) — **VERIFIED (MERGED `PR #46` / `421b563`)**:
- **Telemetria Central de Fallback (`telemetry/fallback.py`, `models.py`)**: adicionado `_FrozenDTO` `FallbackEvent`, `emit_fallback_event()` escrevendo JSON estruturado exclusivamente em `sys.stderr` (mantendo `stdout` limpo para JSON/JSON-RPC/protojson), `capture_fallback_events()` isolado por `ContextVar`, exportação em `telemetry/__init__.py` e `__init__.py` e domínio `"telemetry"` em `ContextAwarePromptRefiner`.
- **Sistema 1 Neural-First (`system_one/{nli_engine,outlines_engine,router}.py`, `cli/commands/system_one.py`, `pyproject.toml`)**: `SystemOneRouter()` e `decide --engine auto` agora instanciam `ONNXNLIDecisionEngine(fallback_to_heuristic=True)` por padrão com auto-descoberta de `models/*.onnx`, captura detalhada de erro de DLL/import (`_import_error`, útil no Windows Sandbox sem VC++ Redistributable), emissão de `FallbackEvent` em todas as transições de fallback (`ONNX` e `Outlines`) e propagação de `engine_name`/`fallback_reason` em `ChoiceDecision`, `NoulDecision` e `ScoreDecision`.
- **Anticipator, Wrapper MCP & Hooks (`anticipator.py`, `hooks_runner.py`, `launch_mcp.mjs`, `mcp_config.json`, `.agents/hooks.json`)**: `AnticipationPlan.fallback_warnings` e tag `[FALLBACK:N]` no `PreInvocation` (`<= 300` chars); wrapper `node launch_mcp.mjs` priorizando `.venv` antes de `py`/`python3`/`python` com log JSON em `stderr`; `.agents/hooks.json`, `launch_mcp.py`, `run_hook.py` e `proactive_advisor.py` alinhados à prioridade `.venv` e logs estruturados.
- **TDD & Evidências**: [ADR-040](docs/adr/ADR-040-onnx-default-mcp-wrapper-and-observable-fallbacks.md), [PR-CORP-048](docs/pull_requests/PR-CORP-048.md), `tests/test_fallback_telemetry_and_onnx_default.py` (8 testes Shift-Left TDD).

### Onda Concluída ✅ — `IMP-0046` / `ADR-039` (Unificação das Fases Completas no Pipeline Principal & Runtime FSM) — **VERIFIED (MERGED `PR #45` / `63868d6`)**:
- **Contratos & FSM Completa (`models.py`, `orchestrator/graph.py`, `cli/commands/orchestrator.py`)**: `AgentState` (`_FrozenDTO`) estendido com `adversarial_verdict`, `chaos_matrix`, `structural_invariants` e `phase_history`; `AutonomousEngineeringGraph` ganhou `step_red_team()` (1.5), `step_transcend()` (1.6) e `step_reverify()` (1.7, com bloqueio estrito quando `HARDEN_REQUIRED` sob `strict_adversarial=True`), `execute_step()` percorre as 8 fases completas, `run_pipeline()` registra checkpoints e `chaos_tdd_scenarios`, e `fsm_to_mermaid()` + `DAG_PHASES` / `DAG_TRANSITIONS` expõem o ciclo completo preservando compatibilidade retroativa de `step_plan()`.
- **Protocolo & Skill Unificados (`.agents/`)**: [corp-pipeline-orchestrator.md](.agents/rules/corp-pipeline-orchestrator.md), [corp-pipeline/SKILL.md](.agents/skills/corp-pipeline/SKILL.md) e [workflow-registry.md](.agents/orchestration/workflow-registry.md) unificados para incluir explicitamente Fases `0 -> 1 -> 1.5 (Red Team) -> 1.6 (Transcendência) -> 1.7 (Re-Verificação / Chaos Matrix) -> Gate 1 -> 2 (TDD) -> 3 (Implementação) -> 4 (Pre-Flight) -> 5/Gate 2 (Entrega) -> 6 (Melhoria Contínua & state.md)`.
- **Auto-Wiring & TDD (`prompt/refiner.py`, `tests/test_complete_pipeline_phases.py`)**: `ContextAwarePromptRefiner` mapeia termos dialéticos (`red team`, `transcend`, `dialectic`, `reverify`, `chaos`) para `orchestrator` + `adversarial.py`; 8 testes Shift-Left TDD dedicados (`PR #45` / [PR-CORP-047](docs/pull_requests/PR-CORP-047.md)).

### Onda Concluída ✅ — `IMP-0045` / `ADR-038` (Staff Tech Lead & Mentor Engine Automático) — **VERIFIED (MERGED `PR #44` / `078c369`)**:
- **Motor & Contratos (`staff_mentor.py`, `models.py`)**: 7 novos DTOs `_FrozenDTO` (`StaffMentorDepth`, `LaymanAnalogyBlock`, `ProductionTipBlock`, `InterviewDefenseBlock`, `StaffQuizQuestion`, `StaffQuizFeedback`, `StaffBriefReport`), extensões retrocompatíveis em `AnticipationPlan` (`staff_brief`, `staff_brief_summary`) e motor `StaffMentorEngine` ancorado em AST (`CachedASTCodebaseIndexer`), `BlastRadiusAnalyzer` e `AdversarialLoopCoordinator` com disparo adaptativo por risco (`QUICK_TIP` em `LOW`, dossiê em 3 camadas + Banca Simulada `evaluate_quiz_answer()` em `MEDIUM`/`HIGH`).
- **Auto-Wiring Completo (5 Elos + Hooks + MCP)**: exportação em `__all__`, subcomando CLI `staff-brief`, domínio `"mentor"` em `ContextAwarePromptRefiner`, 8ª ferramenta MCP read-only `staff_brief` (`mutating=False`), acoplamento automático em `ProactiveAnticipator` + `PreInvocation` (`MENTOR:TIP` / `MENTOR:FULL` dentro de `<= 300` chars) e `CapabilityWiringAuditor` `50/50 PASS`.
- **Orquestração & Merge (`078c369`)**: persona `staff-tech-lead-mentor.md`, skill `DAILY` `staff-mentor` (`22 DAILY / 310 LIBRARY`) e `PR #44` mergeado na `origin/main`, promovido a `VERIFIED` no backlog.

### Onda Concluída ✅ — `IMP-0044` (Fallback `python` no `PATH` & Injeção `.venv` em `launch_mcp.py`) — **VERIFIED**:
- **Launcher MCP (`.agents/plugins/corporate-engineer/launch_mcp.py`)**: extraído `build_child_env()` para prepender `target_python.parent` (`.venv/Scripts` ou `.venv/bin`) ao `PATH` dos subprocessos do servidor MCP, mantendo `PYTHONPATH` e `PYTHONUNBUFFERED`.
- **Resolução Cross-Environment (`tests/test_mcp_server_and_plugin.py`)**: adicionado `_resolve_mcp_command()` (fallback para `py` no Windows e `sys.executable` quando `python` não está no `PATH` global) + 2 novos testes Shift-Left TDD (`test_resolve_mcp_command_fallback_without_python_on_path` e `test_launch_mcp_injects_venv_bin_into_child_path`).
- **Pre-Flight na branch**: **446/446 PASS** (`66.34s` executando `.venv\Scripts\pytest -q` diretamente), 0 erros Ruff (193 arquivos), 0 erros Mypy (109 arquivos), 0 secrets, `audit --wiring` PASS.

### Onda Concluída ✅ — `IMP-0043` / `ADR-037` (Red Team + Transcendência no `PreInvocation`, Planejamento `MEDIUM`/`HIGH` & Tool MCP `dialectic`) — **VERIFIED (MERGED `PR #42`)**:
- **PreInvocation & ProactiveAnticipator**: `ProactiveAnticipator.anticipate()` (`anticipator.py`) e `hooks_runner.generate_pre_invocation_hook_output()` (`hooks_runner.py`) executam automaticamente o `AdversarialLoopCoordinator` (Fases 1.5 → 1.6 → 1.7) para tarefas `MEDIUM`/`HIGH` (mantendo fast-path `LOW` e teto `<= 300` chars no turno 1).
- **Contratos DTO (`models.py`)**: `AnticipationPlan` recebeu campos congelados opcionais `adversarial_verdict` e `dialectical_summary`.
- **MCP Server (`mcp/server.py`)**: exposta a 7ª ferramenta read-only `dialectic` (`mutating=False`) retornando `RedTeamAttackReport`, `TranscendencePlan` e `chaos_matrix`.
- **Protocolo de Planejamento (`.agents/`)**: [corp-pipeline-orchestrator.md](.agents/rules/corp-pipeline-orchestrator.md), [plan.md](.agents/workflows/plan.md) e [plan_v2/SKILL.md](.agents/skills/plan_v2/SKILL.md) acoplados para exigir `dialectic` em tarefas `MEDIUM`/`HIGH` antes do Gate 1.
- **Pre-Flight na `main` (`94b4525`)**: **444/444 PASS** (`64.63s` com `.venv\Scripts` no `PATH`), 0 erros Ruff (193 arquivos), 0 erros Mypy (109 arquivos), 0 secrets, `audit --wiring` PASS.

### Onda Pós-Merge `IMP-0042` / `ADR-036` (Validação & Hardening do Plugin MCP — **MERGED `PR #41`**):
- **Plugin MCP Workspace (`.agents/plugins/corporate-engineer/`)**: corrigida resolução de `cwd = pluginRoot` com `launch_mcp.py` (`python` no `PATH` -> `.venv` + `src/` + `--workspace ../../..`) em `mcp_config.json`, adicionado `assets/logo.svg` e `"logo"` em `plugin.json`; `agy plugin validate --strict` aprovado com zero avisos e teste TDD dedicado em `tests/test_mcp_server_and_plugin.py`.
- **`CorporateEngineerMCPServer`** (`mcp serve`): servidor stdio JSON-RPC 2.0 base (6 ferramentas read/audit iniciais, expandidas para 7 no `IMP-0043`), `protocolVersion="2024-11-05"`, `allow_mutations=False`.
- **Honestidade de Execução & Hooks**: `run_pipeline(dry_run=False, code_executor=None)` retorna `SIMULATED_NO_EXECUTOR`; `SwarmCoordinator` marca papéis não implementados como `SKIPPED`; 5 hooks em `.agents/hooks.json` validados com `rc=0` e JSON válido (`session_start` 294 chars).
- **Pre-Flight na `main` (`2e51c85`)**: **437/437 PASS** (69.57s), 0 erros Ruff (189 arquivos), 0 erros Mypy (108 arquivos), 0 secrets, `audit --wiring` PASS.

### Onda P3 (`IMP-0040` + `IMP-0041` / `ADR-035` — Imutabilidade Pydantic v2 & Curadoria de Skills):
- **Imutabilidade Estrita (`IMP-0040`)**: `_FrozenDTO(BaseModel)` com `ConfigDict(frozen=True)` aplicado a **55 modelos** em `src/corporate_engineer/models.py` (mantendo apenas `SwarmMember` e `AgentSpan` mutáveis); consumidores migrados para `model_copy(update=...)` em `graph.py`, `swarm.py`, `router.py` e `lora/validator.py`.
- **Curadoria `DAILY` vs `LIBRARY` (`IMP-0041`)**: mantidas **21 skills `DAILY`** em `.agents/skills/` e realocadas **310 skills `LIBRARY`** para `.agents/skills-library/`, com sincronização de `skills-registry.md` e `ecc-install-state.json`.
- **Qualidade**: [ADR-035](docs/adr/ADR-035-p3-frozen-dtos-and-skills-curation.md), 6 testes em `tests/test_p3_immutability_and_skills_curation.py` (**409/409 PASS**), consenso determinístico `APPROVED` (`92.34/100 Grade A`, `48/48` wired, `577` símbolos AST).

### Onda P2 (`IMP-0037` + `IMP-0038` + `IMP-0039` / `ADR-034` — SSE Real, Executores Plugáveis & Auditoria AST):
- **SSE Real (`IMP-0037`)**: `RemoteMCPSSEClient` (`src/corporate_engineer/mcp/client.py`) com parsing `application/json` e `text/event-stream`, casamento de `id` e rastreamento no `CircuitBreaker` (12 testes).
- **Executores Plugáveis (`IMP-0038`)**: protocolo `RoleExecutor` e analisadores determinísticos reais no `SwarmCoordinator`, além de `code_executor` e `execution_mode` em `AutonomousEngineeringGraph.run_pipeline()` (5 testes).
- **Wiring AST Real (`IMP-0039`)**: `CapabilityWiringAuditor` (`src/corporate_engineer/quality/wiring_auditor.py`) usando `TestASTReferences` em vez de busca textual por substring (6 testes; **403/403 PASS**).

### Onda P1 (`IMP-0032` + `IMP-0033` + `IMP-0036` / `ADR-033` — CLI/Hooks, RAG/LoRA & System-One):
- **Hooks & CLI (`IMP-0032`)**: dispatch dinâmico validado (`^[a-zA-Z0-9_]+$`) em `.agents/orchestration/hooks/run_hook.py`, validação de caminho em `rag eval`, subcomando obrigatório em `mcp`, e isolamento em `sys.stderr` para `--format json --output`.
- **RAG, LoRA & Refiner (`IMP-0033`)**: correção de *cache starvation* em `CachedASTCodebaseIndexer.get_all_symbol_names()`, suporte a generics TypeScript em `LoraSyntaxValidator` e mapeamento `cli/parser.py`/`cli/main.py` em `PromptRefiner`.
- **System-One (`IMP-0036`)**: acurácia sobre `total_runs` em `SystemOneBenchmark`, lazy-loading + `heuristic-fallback` transparente em `ONNXNLIDecisionEngine`, cache de instância em `OutlinesDecisionEngine` e exportação `optimum.onnxruntime` (**380/380 PASS**).

---

## 3. Roteiro Consolidado do Framework (Roadmap)

- `[x]` **Trilha 1 — CLI Modular (`src/corporate_engineer/cli/`)**: 20+ subcomandos (`run`, `audit`, `index`, `dag`, `mcp`, `eval`, `blast-radius`, `telemetry`, `test-surgical`, `decide`, `dataset`, `benchmark`, `swarm`, `prompt`, `lora`, `fix`, `clean`, `anticipate`, `dialectic`, `pr`).
- `[x]` **Trilha 2 — Conectores & Hub MCP (`src/corporate_engineer/mcp/`)**: `StdioMCPClient`, `RemoteMCPSSEClient`, `CircuitBreaker` e `MCPEnterpriseHub`.
- `[x]` **Trilha 3 — AST Indexing & Blast Radius (`src/corporate_engineer/rag/`)**: cache SHA-256 (`CachedASTCodebaseIndexer`), herança/call-graph, análise em lote (`BlastRadiusAnalyzer`) e PBT.
- `[x]` **Trilha 4 — Orquestração & Qualidade (`orchestrator/`, `quality/`, `eval/`)**: FSM/DAG com checkpoints e rollback, `SwarmCoordinator`, `AdversarialLoopCoordinator`, `MutationTestingEngine`, `SemanticCodeEvaluator`, `ASTSelfHealingFixer`, `CapabilityWiringAuditor` e `SafeStorageCleaner`.
- `[x]` **Trilha 5 — System-One & Observabilidade (`system_one/`, `telemetry/`)**: `SystemOneRouter` (Heuristic / Outlines / ONNX NLI), `SystemOneBenchmark`, `AgentTracer` com `ContextVar` OTel e pipeline LoRA.
- `[x]` **Trilha 6 — Corp-Pipeline & Governança (`.agents/`)**: regra `always_on`, 7 registros canônicos, 5 lifecycle hooks e curadoria `21 DAILY / 310 LIBRARY`.
- `[x]` **Trilha 7 — `IMP-0042` / `ADR-036` (IMPLEMENTADO)**: `CorporateEngineerMCPServer` (`mcp serve` + `.agents/plugins/corporate-engineer/`), hooks enxutos sem spam, workflows limpos de Claude Code e honestidade de execução na CLI (`SIMULATED_NO_EXECUTOR`, `SKIPPED`, `fallback_reason`, `dubious ownership`, wiring 49/49). **436/436 PASS** ✅.

---

## 4. Próximos Passos Imediatos

1. `[x]` ~~Implementar `IMP-0043` / `ADR-037` (Red Team + Transcendência no `PreInvocation`, planejamento `MEDIUM`/`HIGH` e tool MCP `dialectic`)~~ — **VERIFIED** (`PR #42`).
2. `[x]` ~~Implementar `IMP-0044` (Fallback de resolução `python` via `py`/`sys.executable` e injeção de `.venv` no `PATH` em `launch_mcp.py`)~~ — **VERIFIED** (mergeado em `origin/main` `0f629c5`).
3. `[x]` ~~Implementar `IMP-0045` / `ADR-038` (Staff Tech Lead & Mentor Engine Automático com 3 camadas + Banca Simulada)~~ — **VERIFIED** (mergeado em `origin/main` `078c369` / `PR #44`).
4. `[x]` ~~Implementar `IMP-0046` / `ADR-039` (Unificação das Fases Completas no Pipeline Principal & FSM)~~ — **VERIFIED** (mergeado em `origin/main` `63868d6` / `PR #45`).
5. `[x]` ~~Implementar `IMP-0047` / `ADR-040` (ONNX padrão no Sistema 1, wrapper `launch_mcp.mjs` e zero fallbacks silenciosos)~~ — **VERIFIED** (mergeado em `origin/main` `421b563` / `PR #46`).
6. `[x]` ~~Implementar `IMP-0048` / `ADR-041` (`EnvironmentDoctor`, auto-reparo `SAFE_LOCAL` com `msvc-runtime` na `.venv` e regra `Resolution-First`)~~ — **IMPLEMENTADO** (`477/477 PASS`).
7. `[ ]` Merge do [PR-CORP-049](docs/pull_requests/PR-CORP-049.md) (`IMP-0048`) na `main` e definição da próxima onda via `/plan` ou `/grill-me`.

---

## 5. Histórico Recente de Modificações do `state.md`

> Entradas anteriores a `2026-11-26T03:00:00-03:00` (`IMP-0035` / P0 e anteriores) estão arquivadas em [docs/history/state_archive_v1.md](docs/history/state_archive_v1.md).

| Data/Hora (ISO) | Autor | Resumo da Alteração |
|---|---|---|
| `2026-12-01T21:27:00-03:00` | Corp-Pipeline Master Orchestrator (`IMP-0048`) | Implementação Full Auto-Wired da `IMP-0048` / `ADR-041` na branch `feat/IMP-0048-environment-doctor-auto-remediation`: `EnvironmentDoctor` (`quality/doctor.py`), 4 DTOs `_FrozenDTO`, `register_windows_dll_directories()` + `msvc-runtime` no extra `[onnx]` (desbloqueando `import onnxruntime 1.32.0` nativamente na `.venv`), suporte CausalLM + guarda de cabeça não calibrada em `nli_engine.py`, CLI `doctor [--fix]`, tool MCP read-only `env_doctor`, `ProactiveAnticipator.doctor_summary` e diretriz `Resolution-First` em `corp-pipeline-orchestrator.md`; Pre-Flight **477/477 PASS** (`95.60s`), Ruff `0` erros (`208` arquivos), Mypy `0` erros (`116` arquivos), `0` secrets, `audit --wiring` `52/52 PASS`. |
| `2026-12-01T20:40:00-03:00` | Corp-Pipeline Master Orchestrator (`IMP-0047` + Merge `origin/main`) | Merge limpo de `origin/main` (`63868d6`, incorporando `PR #45` / `IMP-0046`) em `feat/IMP-0047-onnx-default-mcp-wrapper-fallback-logs`; promovido `IMP-0046` para `VERIFIED`, preservado `PR-CORP-047.md` da `main` e criado `PR-CORP-048.md` para `IMP-0047`. |
| `2026-12-01T20:08:00-03:00` | Corp-Pipeline Master Orchestrator (`IMP-0047` + Pós-Merge `PR #44`) | Promoção de `IMP-0045` para `VERIFIED` após merge do `PR #44` (`078c369`) e implementação Full Auto-Wired da `IMP-0047` / `ADR-040` na branch `feat/IMP-0047-onnx-default-mcp-wrapper-fallback-logs`: `telemetry/fallback.py` (`FallbackEvent` + JSON em `stderr`), `ONNXNLIDecisionEngine` padrão em `SystemOneRouter()` e `decide --engine auto`, `AnticipationPlan.fallback_warnings`, `launch_mcp.mjs` + prioridade `.venv` em `hooks.json`; Pre-Flight **463/463 PASS** (`97.04s`), Ruff `0` erros (`201` arquivos), Mypy `0` erros (`113` arquivos), `0` secrets, `audit --wiring` `51/51 PASS`. |
| `2026-11-29T22:02:00-03:00` | Corp-Pipeline Master Orchestrator (`IMP-0046`) | Implementação `IMP-0046` / `ADR-039` na branch limpa `feat/IMP-0046-complete-pipeline-phases` (derivada de `origin/main` `078c369` pós-PR #44): fases completas (`PLANNING -> RED_TEAM -> TRANSCENDENCE -> REVERIFY -> TDD -> IMPLEMENT -> AUDIT -> DELIVER`) integradas ao FSM `AutonomousEngineeringGraph`, `AgentState`, `DAG_PHASES`, `fsm_to_mermaid()`, `PromptRefiner`, `.agents/rules/corp-pipeline-orchestrator.md` e `.agents/skills/corp-pipeline/SKILL.md`; promoção de `IMP-0045` para `VERIFIED`; Pre-Flight **463/463 PASS**, 0 erros Ruff/Mypy/Secrets, `audit --wiring` `50/50 PASS`. |
| `2026-11-29T21:46:00-03:00` | Corp-Pipeline Master Orchestrator (`IMP-0045` + Merge `origin/main`) | Merge limpo de `origin/main` (`0f629c5`, incorporando `IMP-0044`) em `feat/IMP-0045-staff-mentor-engine` resolvendo conflitos em `state.md` e `improvement-backlog.md`; Pre-Flight pós-merge validado diretamente via `.venv\Scripts\pytest -q`. |
| `2026-11-29T21:21:00-03:00` | Corp-Pipeline Master Orchestrator (`IMP-0045`) | Implementação Full Auto-Wired do `IMP-0045` / `ADR-038` na branch `feat/IMP-0045-staff-mentor-engine`: `StaffMentorEngine` (`orchestrator/staff_mentor.py`), 7 DTOs `_FrozenDTO`, `AnticipationPlan.staff_brief`, disparo adaptativo no `PreInvocation` (`<= 300` chars), CLI `staff-brief`, tool MCP read-only `staff_brief`, mapeamento no `PromptRefiner`, skill `DAILY` `staff-mentor` e persona `staff-tech-lead-mentor.md`; Pre-Flight **453/453 PASS** (`72.10s`), Ruff `0` erros (`196` arquivos), Mypy `0` erros (`111` arquivos), `0` secrets, `audit --wiring` `50/50 PASS`. |
| `2026-11-29T20:52:00-03:00` | Corp-Pipeline Master Orchestrator (`IMP-0044` CI Fix 2) | Removida mutação global `monkeypatch.setattr(os, "name", "nt")` em `tests/test_mcp_server_and_plugin.py` substituindo por parâmetro explícito `os_name` em `_resolve_mcp_command()` (evita `NotImplementedError: WindowsPath` no `cacheprovider` do `pytest` em Linux); Pre-Flight **446/446 PASS** (`69.19s`), Ruff/Mypy/Secrets/Wiring `0` erros. |
| `2026-11-29T20:38:00-03:00` | Corp-Pipeline Master Orchestrator (`IMP-0044` CI Fix) | Correção cross-platform em `tests/test_mcp_server_and_plugin.py` (`PureWindowsPath` e `base_env["PATH"]` POSIX/Windows) para runner `ubuntu-latest` do `PR #43`; Pre-Flight **446/446 PASS** (`70.64s`), Ruff 0 erros (`194` arquivos), Mypy 0 erros (`109` arquivos), `0` secrets, `audit --wiring` PASS. |
| `2026-11-29T19:56:00-03:00` | Corp-Pipeline Master Orchestrator (`IMP-0044`) | Implementação `IMP-0044` na branch `fix/IMP-0044-mcp-python-path-fallback`: `build_child_env()` em `launch_mcp.py` propagando `.venv` no `PATH` e `_resolve_mcp_command()` + 2 testes TDD em `tests/test_mcp_server_and_plugin.py`; Pre-Flight **446/446 PASS** (`66.34s` via `.venv\Scripts\pytest -q` direto), 0 erros Ruff/Mypy/Secrets, `audit --wiring` PASS. |
| `2026-11-29T19:44:00-03:00` | Corp-Pipeline Master Orchestrator (Pós-Merge `PR #42`) | Sincronização pós-merge do `PR #42` na `main` (`94b4525`): promoção de `IMP-0043` para `VERIFIED` em `improvement-backlog.md`, atualização de `state.md` (`Branch Ativa: main`) e Pre-Flight na `main`: **444/444 PASS** (`64.63s` com `.venv\Scripts` no `PATH`; observação de `443/444` sem `python` no `PATH` da sandbox), 0 erros Ruff (193 arquivos), 0 erros Mypy (109 arquivos), 0 secrets, `audit --wiring` PASS. |
| `2026-11-29T01:15:00-03:00` | Corp-Pipeline Master Orchestrator (`IMP-0043`) | Implementação `IMP-0043` / `ADR-037` na branch `feat/IMP-0043-preinvocation-redteam` + merge limpo de `origin/main` (`2e51c85`, PR #41): `AdversarialLoopCoordinator` acoplado ao `ProactiveAnticipator` e `PreInvocation` (`<= 300` chars) para risco `MEDIUM`/`HIGH`, ferramenta MCP read-only `dialectic`, atualização de `corp-pipeline-orchestrator.md`/`plan.md`/`plan_v2`; Pre-Flight **444/444 PASS**, 0 erros Ruff/Mypy/Secrets, `audit --wiring` PASS. |
| `2026-11-29T00:26:00-03:00` | Corp-Pipeline Master Orchestrator (Pós-Merge PR #40) | Sincronização pós-pull na `main` (`4a652e2`); correção de `cwd = pluginRoot` em `.agents/plugins/corporate-engineer/mcp_config.json` via `launch_mcp.py`, adição de `assets/logo.svg` e `"logo"` em `plugin.json` (`agy plugin validate --strict` 0 avisos); novo teste TDD em `tests/test_mcp_server_and_plugin.py`; promoção de `IMP-0001`–`IMP-0042` para `VERIFIED` no backlog; Pre-Flight **437/437 PASS** (69.57s). |
| `2026-11-27T21:57:00-03:00` | `agents-cleaner` (`IMP-0042` Swarm — Turnover Final) | Métricas finais do Pre-Flight registradas: **436/436 PASS** (239.31s), 0 erros Ruff (188 arquivos), 0 erros Mypy (108 arquivos), 0 secrets, `audit --wiring` 49/49, MCP handshake `RC=0` / 6 tools. `IMP-0042` marcado `IMPLEMENTED` em `improvement-backlog.md`; `docs/pull_requests/PR-CORP-042.md` criado; Trilha 7 do roadmap marcada `[x]`. |
| `2026-11-27T21:15:00-03:00` | `agents-cleaner` (`IMP-0042` Swarm) | Compactação do `state.md` (`90,7 KB` → `<12 KB`) movendo sessões de `IMP-0035` e anteriores para `docs/history/state_archive_v1.md`; atualização de `session_start.py` (`<=600` chars), `proactive_advisor.py`, `.agents/hooks.json`, `.agents/workflows/`, `.agents/rules/corp-pipeline-orchestrator.md` e `.agents/orchestration/*-registry.md` conforme `ADR-036`. |
| `2026-11-27T19:49:00-03:00` | Corp-Pipeline Master Orchestrator (Swarm P3) | Onda P3 (`IMP-0040` + `IMP-0041` / `ADR-035`): `_FrozenDTO` em 55 modelos Pydantic v2, migração para `model_copy(update=...)`, curadoria `21 DAILY / 310 LIBRARY`. Pre-Flight: **409/409 PASS** (127.40s), 0 erros Ruff/Mypy/Secret Scan, `audit --wiring` PASS (`48/48`), consenso `APPROVED` (`92.34/100 Grade A`). |
| `2026-11-26T05:13:00-03:00` | Corp-Pipeline Master Orchestrator (Senior Swarm P2) | Onda P2 (`IMP-0037`–`IMP-0039` / `ADR-034`): SSE `text/event-stream` no `RemoteMCPSSEClient`, `RoleExecutor` + analisadores reais no `SwarmCoordinator`, `code_executor` em `run_pipeline()` e auditoria AST em `CapabilityWiringAuditor`. Pre-Flight: **403/403 PASS**, 0 erros Ruff/Mypy/Secret Scan. |
| `2026-11-26T03:03:00-03:00` | Corp-Pipeline Master Orchestrator (Swarm P1) | Onda P1 (`IMP-0032`, `IMP-0033`, `IMP-0036` / `ADR-033`): dispatch dinâmico em `run_hook.py`, CLI `sys.stderr` isolation, fix de cache AST, generics TS no validador LoRA e `heuristic-fallback` transparente no System-One. Pre-Flight: **380/380 PASS**, 0 erros Ruff/Mypy/Secret Scan. |
