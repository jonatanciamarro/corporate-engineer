# ADR-044: Garantia de Ativação em Runtime — Auditoria de Alcançabilidade AST & Promoção de Módulos ao Loop Vivo

- **Status**: Proposed (Gate 1)
- **Data**: 2026-12-03
- **Ticket / Melhoria**: `IMP-0052` (Zero Código de Prateleira)
- **Autores**: Corp-Pipeline Master Orchestrator
- **Branch**: `feat/IMP-0052-runtime-reachability-audit` (derivada de `origin/main` `d5f4804`, pós-merge `PR #50`)

---

## 1. Contexto & Problema

O `CapabilityWiringAuditor` (`audit --wiring`) garante hoje **cinco elos estáticos**: contrato Pydantic v2, exportação em `__all__`, registro em `cli/parser.py`/`cli/main.py`, mapeamento em `PromptRefiner.DOMAIN_KEYWORDS` e presença em `tests/`. Nenhum desses elos prova que o módulo **executa** no ciclo de vida do agente.

Auditoria AST conduzida nesta sessão (`IMP-0052`, Gate 1) sobre `src/corporate_engineer/`:

- **Roots reais**: scripts efetivamente despachados por `.agents/hooks.json` (via convenção `<hook>.py` do `run_hook.py`) + `_TOOL_SPECS`/handlers ativos de `mcp/server.py`.
- **Semântica**: arestas de import resolvidas por AST, **sem contar `__init__.py` como ponte** (re-export não prova uso).
- **Resultado**: 53 módulos-folha de domínio → **25 vivos** (21 alcançáveis por hooks + 4 exclusivos de MCP) e **17 exclusivos de CLI** (além dos 10 arquivos da própria superfície CLI).

| Módulo CLI-only | Domínio |
|---|---|
| `lora/{generator,validator,exporter}` | Pipeline LoRA (treino/export manual) |
| `mcp/{hub,client,circuit_breaker}` | Hub MCP corporativo e clientes |
| `orchestrator/{graph,swarm}` | FSM/DAG e consenso multi-papel |
| `quality/{gate,mutation,storage_cleaner}` | Gate de qualidade, mutação, limpeza |
| `system_one/{dataset,repo_extractor,trainer,benchmark,outlines_engine}` | Dataset, treino e benchmark do Sistema 1 |
| `telemetry/tracer` | Rastreamento de spans |

**Impacto direto e imediato**: a Onda 2 (`IMP-0050` / `ADR-043`) adicionou poda semântica em `mcp/hub.py` e quatro geradores em `system_one/dataset.py` — ambos estão **exatamente** no conjunto CLI-only. O valor entregue só alcança o agente quando esses módulos são disparados pelo loop vivo.

**Risco de governança**: a suíte verde (495 testes) dá falsa sensação de cobertura; módulos inalcançáveis em runtime acumulam manutenção sem entregar comportamento ao agente ("código de prateleira").

---

## 2. Requisitos Não-Funcionais & SLAs

- **Determinismo & Custo**: auditoria 100% AST (não importa nem executa os módulos analisados), concluída em **`< 2 s`** sobre o repositório atual.
- **Zero Falso Positivo Estrutural**: `__init__.py` nunca conta como ponte; imports absolutos, relativos e `TYPE_CHECKING` são resolvidos; dispatch dinâmico do `run_hook.py` é modelado a partir do `hooks.json` (fonte autoritativa).
- **Allowlist Auditável**: toda exceção (`OFFLINE_TOOL`) é declarada em código com justificativa e revisada em PR — nunca um arquivo solto.
- **Retrocompatibilidade**: `audit --wiring` segue **aprovando** (relatório informativo); somente `audit --wiring --strict` **falha** quando há módulo sem destino declarado. O pre-push já executa `audit --strict`.
- **Segurança de Superfície MCP**: novas tools são **read-only por padrão** (`allow_mutations=False`); a única operação potencialmente pesada (`mutation_test`) executa confinada a diretório temporário e nunca altera o workspace.

---

## 3. Decisão Arquitetural

Adotar um **único mecanismo de prova de ativação** (auditoria AST) acoplado a **um conjunto explícito de destinos** por módulo.

### 3.1. `RuntimeReachabilityAudit` (`quality/wiring_auditor.py`, `models.py`)

Novo DTO imutável `RuntimeReachabilityReport(_FrozenDTO)`:

- `total_modules: int`, `live_hook_modules: list[str]`, `live_mcp_modules: list[str]`, `offline_tool_modules: list[str]`, `cli_only_modules: list[str]`, `orphan_modules: list[str]`, `passed: bool`, `remediation_actions: list[str]`.

Algoritmo: coleta de nós (módulos-folha), arestas de import via AST (sem `__init__`), roots `LIVE_HOOK` (hooks.json) + `LIVE_MCP` (`_TOOL_SPECS` ativos), fechamento transitivo e classificação em `LIVE_HOOK` / `LIVE_MCP` / `OFFLINE_TOOL` (allowlist) / `ORPHAN`. `cli/` é superfície, não domínio — exceto `cli/__main__.py`, declarado como shim de entrada na allowlist.

### 3.2. Promoção de 6 alvos ao loop vivo

| Módulo | Veículo de ativação | Contrato |
|---|---|---|
| `orchestrator/graph.py` | Tool MCP `pipeline_checkpoint` | `AutonomousEngineeringGraph` em modo leitura (fases, `fsm_to_mermaid`, último checkpoint) |
| `orchestrator/swarm.py` | Tool MCP `swarm_consensus` | Consenso multi-papel read-only (sem executores de escrita) |
| `quality/gate.py` | Hook `session_turnover_gate` + Tool MCP `quality_gate` | `QualityGateRunner` no Stop do ciclo |
| `quality/mutation.py` | Tool MCP `mutation_test` | Mutação confinada em `tmp` com teto de mutantes |
| `telemetry/tracer.py` | Instrumentação de `orchestrator/hooks_runner.py` e `mcp/server.py` | `AgentTracer` emitindo spans em hooks e tools |
| `mcp/hub.py` + `system_one/{dataset,repo_extractor}` | Tool MCP `hub_prune_tools` + `dataset_extract` | Torna a poda semântica e os geradores Wave 2 (ADR-043) alcançáveis |

Cada alvo cumpre os **6 elos** (contrato Pydantic, `__all__`, CLI/exposto, `PromptRefiner`, teste, **disparo vivo**).

### 3.3. Allowlist `OFFLINE_TOOL` (8 módulos, justificativa explícita)

`lora/{generator,validator,exporter}`, `system_one/{trainer,benchmark,outlines_engine}`, `mcp/{client,circuit_breaker}`, `quality/storage_cleaner` — execução manual/offline por natureza (treino, benchmark, manutenção e biblioteca para consumidores externos). Permanecem cobertos por testes e pela CLI; não são removidos nesta onda.

### 3.4. Enforcement

`audit --wiring --strict` falha com `ORPHAN` ou módulo CLI-only fora da allowlist. `audit --wiring` apenas reporta. O hook `pre-push` herda a trava sem mudança de contrato.

### 3.5. Invariante 9 (6 elos)

`AGENTS.md`, `GEMINI.md` e `.agents/rules/corporate-quality-gate.md` passam a exigir o elo **disparo vivo** (Hook / MCP / Workflow) para toda nova implementação.

---

## 4. Consequências & Riscos

- **Positivas**: elimina código de prateleira de forma mensurável; torna auditável a promessa do `IMP-0050`; impede regressão por esquecimento de fiação; a matriz de módulos vivos vira artefato de governança.
- **Riscos & Mitigações**:
  - *Falso negativo por import dinâmico* (ex.: `importlib`): mitigado por allowlist explícita e por mapear `run_hook.py` a partir do `hooks.json`, não da convenção de diretório.
  - *Latência no Stop hook* ao rodar o `QualityGateRunner`: mitigado com escopo restrito, timeout de 15s já configurado no hook e fast-path quando não há mudanças.
  - *Superfície MCP ampliada*: mitigado com tools read-only por padrão, `allow_mutations=False` e teste de contrato por tool.
  - *Quebra de PRs em andamento*: mitigado pela adoção em `--strict` e pela allowlist inicial dos 8 módulos.
