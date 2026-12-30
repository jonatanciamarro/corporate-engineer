# Plano: IMP-0136 - Executor OpenCode injetavel no `cli run`

- **Ticket**: IMP-0136 (P0, backlog; implementacao exige Gate 1)
- **Branch alvo**: `feat/IMP-0136-opencode-executor`
- **ADR**: `docs/adr/ADR-071-imp0136-opencode-executor-cli-run.md` (Proposto)
- **Risco**: HIGH (fronteira de execucao de codigo / subprocesso)
- **Advisor (Fase 0.c)**: `frontier_advise` GATE_1 = `CONFIRM` (com falsificacao: contratos/chaos 0 falhas; bloquear path traversal; rollback por branch/revert)
- **Dialectic (heuristica)**: `VERIFIED/INSUFFICIENT_EVIDENCE` (0 hardenings, eixos UNKNOWN) => plano deve criar probes/testes executaveis reais (nao confiar no heuristico).

## 1. Declaracao do problema e drivers

### Problema
O `cli run` monta `AutonomousEngineeringGraph` e chama `run_pipeline(...)` sem `code_executor` (`src/corporate_engineer/cli/commands/orchestrator.py`). Em `graph.py`, `no_executor = (not dry_run) and (code_executor is None)` marca o run como simulado; em `graph_phases.py`, `run_implement_audit_loop` retorna `RunExecutionStatus.SIMULATED_NO_EXECUTOR` na fase AUDIT. O caminho live da CLI nao chega ao Gate 2/DELIVER. O `ASTSelfHealingFixer` so corrige AST de arquivos existentes.

### Driver
Fechar a lacuna P0 do pipeline real (Fase 0 -> Gate 2) para execucao live honesta com capacidade real de alteracao de codigo.

### KPIs / criterios de sucesso
- `cli run` live sem executor disponivel falha cedo (fail-closed) com acao clara; nao consome fases caras e nao termina tardiamente como "simulado".
- `cli run` live com executor OpenCode (ou stub injetado) produz `CodeDiff` validado e alcanca Gate 2/DELIVER no teste.
- `--dry-run` preservado.
- Path traversal/absoluto/symlink escape e segredo no diff/log => bloqueio.
- Pre-flight verde: ruff, mypy, pytest, secret scan, `audit --contracts --wiring --strict`.

## 2. Matriz de trade-offs

| Criterio | A (Recomendada / escolhida no escopo) | B (Alternativa) |
|---|---|---|
| Arquitetura | Adapter OpenCode aplica no workspace; pipeline coleta diff e valida/converte em `CodeDiff` | Executor retorna patch estruturado para pipeline aplicar |
| Acoplamento | Medio (comando OpenCode configuravel) | Alto no formato de saida LLM |
| Testabilidade | Alta (override comando/env; stub que cria arquivo) | Media (precisa fixture de patch perfeito) |
| Seguranca | Boa com validacao pos-diff + secret scan + sanitizacao | Boa se schema estrito, mas fragil |
| Rollout | **Default ligado** (decisao do usuario) com fail-closed acionavel quando indisponivel | Opt-in por flag (mais conservador) |
| Custo/latencia | Depende do OpenCode; timeout limita | Similar |
| Risco principal | Ambiente sem OpenCode/auth; subprocesso | Parsing/format drift |

Decisao: Opcao A, com comando configuravel e guardas fail-closed. Risco do default ligado mitigado por falha precoce clara.

## 3. Contratos formais e DTOs (Shift-Left)

### Contrato proposto
- `CodeExecutor` (Protocol/callable tipado): recebe contexto minimo (`workspace_root`, `task`/`ticket_id`, `prompt` ou `RevisedPromptSpec`, limites) e retorna `list[CodeDiff]` (ou resultado tipado que o grafo normaliza).
- `CodeExecutorConfig` (`_FrozenDTO`): `kind` (`opencode`), `command` (list/str segura), `timeout_seconds`, `enabled`, `env_allowlist`/overrides minimos.
- `CodeExecutorResult` (`_FrozenDTO`): `diffs`, `changed_files`, `stdout_sanitized`, `stderr_sanitized`, `exit_code`, `timed_out`.
- Erro tipado: `CodeExecutorError`/`ExecutionBlocked` com `action_required`.

### Validacoes (invariantes)
- Workspace-bound: todo path resolvido dentro de `workspace_root`; rejeitar absoluto, `..`, symlink escape.
- Secret scan: bloquear se segredo detectado no diff/arquivos alterados/logs capturados.
- Exit code != 0 ou timeout => fail-closed com mensagem acionavel.
- `--dry-run`: nao invoca executor real.

### SDD (MEDIUM/HIGH)
- Criar `docs/specs/IMP-0136/{requirements.md,design.md,tasks.md}` com `REQ-IMP-0136-*` antes/na entrega da implementacao (rastreabilidade por `spec-traceability`).

## 4. Modelagem de ameacas, Red Team e testes

| STRIDE | Ameaca | Mitigacao | Teste |
|---|---|---|---|
| Spoofing | Executor "falso" injeta resultado | contrato tipado + origem/config explicita | unit config/dispatch |
| Tampering | diff altera arquivo fora do workspace | resolver paths e bloquear escape | RED: traversal/absoluto/symlink |
| Repudiation | falta evidencia do que rodou | registrar comando sanitizado/exit/changed_files em `details` | assert details |
| Information Disclosure | segredo em stdout/stderr/diff | secret scan + redacao de logs | RED: segredo no output/diff |
| DoS | executor trava | timeout configuravel + kill/cleanup | RED: timeout |
| Elevation of Privilege | comando herdando env sensivel | env minimo/allowlist, sem shell=True | unit subprocess args |

### Dialectic/chaos (evidencia)
- CLI dialectic (HIGH, force-attack, target files graph/graph_phases/cli): verdict `INSUFFICIENT_EVIDENCE`, eixos UNKNOWN, chaos baseline nao executavel. **Acao**: tornar riscos executaveis via testes abaixo.

### Testes RED obrigatorios (Shift-Left)
- `test_run_live_without_executor_fails_early_actionable` (novo comportamento; substitui expectativa tardia no ponto de entrada CLI/live path conforme decisao).
- `test_run_live_with_fake_executor_reaches_gate2` (graph/API).
- `test_cli_run_with_opencode_executor_flag_uses_adapter` (parser+handler wiring).
- `test_executor_blocks_path_traversal_and_absolute_paths`.
- `test_executor_blocks_secret_in_diff_or_logs`.
- `test_executor_timeout_fail_closed`.
- `test_dry_run_does_not_invoke_executor`.
- `test_opencode_adapter_collects_diff_to_codediff` (workspace temp git).

## 5. Rollback e blast radius

### Blast radius
- `cli/commands/orchestrator.py` (comportamento `run`).
- `orchestrator/graph.py` / `orchestrator/graph_phases.py` (fluxo live).
- Possivel `models`/exports (contrato novo).
- Consumidores: usuarios de `cli run`, testes `test_runtime_honesty_and_wiring.py`.

### Rollback
- Reverter commit(s) da IMP na branch; sem migracao de dados.
- Manter `--dry-run` intacto.
- Se default ligado causar incidente, hotfix para default opt-in (`--executor opencode`) sem remover contrato.

## 6. Roteiro cirurgico (6 elos)

1. **Modelos/contrato**: adicionar DTO/protocolo de executor em `models/` (ou `orchestrator/` conforme fronteira) + export em `models/__init__.py` / `__all__`.
2. **Executor adapter**: novo modulo pequeno (ex.: `orchestrator/code_executor.py` ou `orchestrator/executors/opencode.py`) com comando configuravel, coleta diff, validacao path/segredo, timeout.
3. **Graph**: `run_pipeline`/`_run_implement_audit_loop` recebe modo fail-closed precoce; quando executor presente, executa e converte diffs; preserva dry-run.
4. **CLI**: `register_run_parser` adiciona `--executor` (e opcional `--executor-command`/env), `handle_run` resolve adapter e injeta.
5. **Wiring/refiner/registries**: atualizar capability/refiner mapping e allowlist/wiring para novo modulo; docstrings/exports.
6. **Testes/docs**: RED->GREEN, atualizar `test_runtime_honesty_and_wiring.py`, adicionar spec SDD IMP-0136, atualizar state/backlog no turnover.

## 7. Sintese pedagogica / defesa (Staff)

- **Analogia**: o executor e um "terceirizado com cracha e lista de salas": pode trabalhar, mas so nas salas permitidas, com revista na saida (diff/secret scan) e prazo (timeout).
- **Macete de producao**: coletar diff depois da execucao e validar por path/segredo e mais robusto do que confiar em patch "bonito" gerado pelo LLM.
- **Defesa Staff**: priorizei contrato + fail-closed + testes de abuso (traversal/segredo/timeout) antes de ligar default; o rollout pode ser revertido para opt-in sem quebrar o contrato.

## Gate 1 (obrigatorio)

Aprovar explicitamente este plano/ADR antes de escrever codigo de producao. Proximo passo apos aprovacao: criar `docs/specs/IMP-0136/*` (SDD) e iniciar RED.