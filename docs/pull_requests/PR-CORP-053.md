# PR-CORP-053 -- feat(quality,mcp,orchestrator): IMP-0052 -- Runtime Reachability Audit & Zero Código de Prateleira (ADR-044)

> **Branch**: `feat/IMP-0052-runtime-reachability-audit`
> **Base**: `main` (`d5f4804`, pós-merge `PR #50`)
> **ADR**: `docs/adr/ADR-044-runtime-reachability-audit.md`
> **Data**: `2026-12-03`
> **Pre-Flight**: `APPROVED (510/510 PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0052` (Zero Código de Prateleira) |
| Categoria | `ARCHITECTURE` / `GOVERNANCE` / `ORCHESTRATION` |
| Título | Garantia de Ativação em Runtime: Auditoria AST de Alcançabilidade & Promoção de Módulos ao Loop Vivo |
| ADR | `ADR-044` |
| Branch | `feat/IMP-0052-runtime-reachability-audit` |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Pytest | PASS | `510 passed in 225.54s` (`.venv\Scripts\python.exe -m pytest -q`) -- `EXIT=0` |
| Ruff check | PASS | `All checks passed!` -- `EXIT=0` |
| Ruff format | PASS | `221 files already formatted` -- `EXIT=0` |
| Mypy | PASS | `0 issues` (`122 source files`) -- `EXIT=0` |
| Secret Scanner | PASS | `0 secrets` -- `EXIT=0` |
| Wiring + Reachability Strict | PASS | `audit --wiring --strict`: estático `53/53` + `cli_only=[]`, `orphan=[]`, `stale=[]` |
| Dialética (Gate 1) | VERIFIED | `confidence=0.98`, residual `LOW`, Chaos `CHAOS-001` implementado (`test_chaos_001_turnover_gate_survives_cancellation_and_timeout`) |

## 3. Resumo das Mudanças (delta sobre `origin/main` `d5f4804`)

### 3.1. Trava mecânica — `RuntimeReachabilityAudit` (`quality/wiring_auditor.py`, `models.py`)

- Novo DTO imutável `RuntimeReachabilityReport(_FrozenDTO)` com buckets `live_hook_modules`, `live_mcp_modules`, `offline_tool_modules`, `cli_only_modules`, `orphan_modules`, `stale_allowlist_modules`, `remediation_actions`.
- Auditoria 100% AST sobre módulos-folha de `src/corporate_engineer/`: **`__init__.py` nunca é ponte** (re-export não prova uso); roots = hooks efetivamente despachados por `.agents/hooks.json` (dispatch por convenção do `run_hook.py`) + `mcp/server.py`; fechamento transitivo de imports.
- Allowlist versionada em código (`DEFAULT_OFFLINE_TOOL_ALLOWLIST`) com detecção de entradas podres (`stale_allowlist_modules` falha o gate).
- `QualityGateRunner.run_wiring_audit(strict_reachability=True)`: `audit --wiring` segue report-only; `--strict` (executado pelo hook `pre-push`) **falha** com módulo CLI-only sem allowlist ou órfão.
- `cli/__main__.py` tratado como shim de entrada (fora do escopo de domínio).

### 3.2. Promoção de 6 capacidades ao loop vivo (`mcp/server.py`, `orchestrator/`, `quality/`)

| Tool MCP (read-only) | Módulo ativado | Contrato |
|---|---|---|
| `pipeline_checkpoint` | `orchestrator/graph.py` | FSM (`PIPELINE_PHASES`, `PIPELINE_TRANSITIONS` — fonte única movida do CLI para o grafo) + `fsm_to_mermaid()` |
| `swarm_consensus` | `orchestrator/swarm.py` | `SwarmCoordinator.run_consensus()` determinístico com fallback de consenso agregado |
| `quality_gate` | `quality/gate.py` | Secret scan + wiring/reachability do workspace (nunca mutante) |
| `mutation_plan` | `quality/mutation.py` | `scan_mutation_points()` apenas leitura — o arquivo mantém bytes idênticos |
| `hub_prune_tools` | `mcp/hub.py` | Catálogo próprio ranqueado pelo fast-guard léxico do `MCPEnterpriseHub` |
| `dataset_extract` | `system_one/{dataset,repo_extractor}.py` | Geração do dataset (Wave 2 opcional + pares NLI) gravada **apenas** no diretório temporário do sistema |

Todas as 16 tools passam a emitir spans via `AgentTracer` (`telemetry/tracer.py`) com `_SERVER_TRACER` protegido por `RLock`; `orchestrator/hooks_runner.py` também instrumenta o caminho `PreInvocation` (promove `telemetry/tracer` via hooks).

### 3.3. Gate de qualidade no Stop hook (`.agents/orchestration/hooks/session_turnover_gate.py`)

- Hook `Stop` executa o fast gate (secret scan + wiring) e reporta reprovações em `stderr` mantendo o contrato `{}` no `stdout`.
- **CHAOS-001**: qualquer falha — inclusive `TimeoutExpired`/cancelamento — é absorvida (`quality gate indisponível (...)`), garantindo que o loop do agente sempre termine limpo.

### 3.4. Invariante 9 — 6 elos (`AGENTS.md`, `GEMINI.md`, `.agents/rules/corporate-quality-gate.md`)

A cadeia de auto-conexão passa a exigir o **6º elo: disparo vivo** (hook em `.agents/hooks.json`, tool ativa no `CorporateEngineerMCPServer` ou workflow). Módulo alcançável apenas pela CLI exige declaração justificada em `DEFAULT_OFFLINE_TOOL_ALLOWLIST`.

### 3.5. Estado final do repositório (42 módulos de domínio)

- **24 `LIVE_HOOK`** (hooks + fechamento), **10 `LIVE_MCP`** (server + fechamento), **8 `OFFLINE_TOOL`** allowlistados (`lora/*`, `system_one/{trainer,benchmark,outlines_engine}`, `mcp/client`, `quality/storage_cleaner`); `mcp/circuit_breaker` tornou-se vivo via `mcp/hub`.
- **Zero `CLI_ONLY`, zero `ORPHAN`, zero `STALE_ALLOWLIST`** — verificado mecanicamente em `test_real_repository_has_no_shelf_code`.

## 4. Invariantes Preservadas

1. **Imutabilidade**: `RuntimeReachabilityReport` é `_FrozenDTO`; nenhuma mutação de DTO existente.
2. **Concorrência**: spans do tracer protegidos por `RLock` + `ContextVar`; nenhuma seção crítica nova.
3. **Least-privilege MCP**: as 6 tools novas são `mutating=False`; `mutation_plan` não escreve; `dataset_extract` grava fora do workspace (temp do sistema), com saneamento de path existente mantido.
4. **Retrocompatibilidade**: `audit --wiring` (sem `--strict`) continua aprovando; payload JSON apenas ganhou a chave `runtime_reachability`.

## 5. Riscos & Mitigações

- *Import dinâmico burla AST*: mitigado por roots autoritativos (`hooks.json`) + allowlist explícita; detecção de allowlist podre impede rot silencioso.
- *Latência no Stop hook*: gate limitado a secret scan + auditoria estática/AST (< 2 s), timeout de 15 s do hook e absorção total de exceções (CHAOS-001).
- *Superfície MCP ampliada*: todas read-only, sem autenticação adicional necessária (mesmo modelo de confiança das 10 tools existentes).

## 6. Checklist de Entrega

- [x] ADR-044 versionado e Gate 1 aprovado (`dialectic` VERIFIED `0.98`)
- [x] Shift-Left TDD: 15 testes novos (RED confirmado antes da implementação), incluindo CHAOS-001
- [x] Pre-Flight completo: `510/510`, Ruff `0`, Format `0`, Mypy `0`, Secrets `0`, Strict wiring PASS
- [x] Invariante 9 (6 elos) propagada para `AGENTS.md`, `GEMINI.md` e `.agents/rules/corporate-quality-gate.md`
- [x] Backlog atualizado (`IMP-0052` -> `IMPLEMENTED`)
- [ ] Push da branch e criação do PR
