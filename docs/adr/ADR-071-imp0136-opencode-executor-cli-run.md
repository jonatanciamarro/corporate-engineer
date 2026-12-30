# ADR-071: Executor OpenCode injetavel no `cli run` (IMP-0136)

- **Status**: Aceito (Gate 1 CONFIRM; implementacao em PR)
- **Data**: 2026-12-29
- **Decisores**: Usuario + agente (grill-me_v2 + frontier-staff-advisor)
- **Relacionado**: `IMP-0136` (P0, SAVED_NOT_APPROVED), diagnostico Fase 0 -> Gate 2 2026-12-29, `test_runtime_honesty_and_wiring.py`

## Contexto e Drivers

`cli run` monta `AutonomousEngineeringGraph` e chama `run_pipeline(...)` sem `code_executor` (`cli/commands/orchestrator.py`). Em `graph.py`, `no_executor = (not dry_run) and (code_executor is None)` marca execucao simulada; em `graph_phases.py`, `run_implement_audit_loop` retorna `SIMULATED_NO_EXECUTOR` na fase AUDIT. Resultado: o caminho live da CLI nao chega ao Gate 2/DELIVER. O `ASTSelfHealingFixer` (`eval/fixer.py`) corrige AST de arquivos existentes, mas nao implementa a mudanca pedida.

Fase 0 (0.a): `prompt refine` classificou incorretamente o dominio como `quality`; revisao humana corrigiu o alvo para `orchestrator/cli/models` (+ testes).  
Fase 0 (0.b): `doctor` HEALTHY.  
Fase 0 (0.c): `frontier_advise` (GATE_1, HIGH) recomendou `CONFIRM`, com criterios de falsificacao (contratos/chaos 0 falhas; bloquear path traversal; rollback por branch/revert).

## Decisao (grill-me_v2)

### Nivel 1 - Escopo e fronteiras
- **Entra**: contrato/DTO de executor plugavel + adapter OpenCode/harness + wiring em `cli run`/graph + validacao de path/escopo/segredo + comportamento fail-closed quando o executor nao estiver disponivel/configurado corretamente.
- **Fora**: executor `command/patch` generico nesta IMP; mudanca de semantica do `--dry-run`; mudanca de gates; auto-merge; logica LLM nova dentro do grafo.

### Nivel 2 - Arquitetura e stack
- Adapter OpenCode aplica mudancas no workspace (cwd=workspace, timeout/budget). O pipeline coleta o diff apos a execucao (git/snapshot), valida e converte para `CodeDiff`.
- Invocacao por comando configuravel (default OpenCode), com override por config/env para testes/CI; prompt/spec passado por arquivo temporario/stdin controlado; stdout/stderr capturados e sanitizados.

### Nivel 3 - NFRs
- Timeout configuravel (default conservador).
- Fail-closed em: executor ausente/indisponivel, exit nonzero, timeout, diff fora do workspace, path proibido/traversal/symlink escape, segredo detectado.
- Sem retry interno do executor (retries permanecem no loop de AUDIT existente).
- Limite de escopo: apenas paths dentro do workspace; paths alterados reportados em `details`.

### Nivel 4 - Seguranca e compliance
- Validacao de path (workspace-bound, bloqueio absoluto/traversal/escape).
- Secret scan no diff/arquivos alterados antes de aceitar o resultado.
- Sanitizacao/redacao de segredos em logs/stdout/stderr.
- Nao injetar segredos no ambiente do executor; prompt/spec por arquivo temporario.

### Nivel 5 - Rollout e testes
- **Escolha do usuario**: "Default ligado" (tentar OpenCode por default no live).
- **Trade-off registrado**: aumenta conveniencia, mas eleva risco de falha em ambientes sem OpenCode/autenticacao. Mitigacao obrigatoria: falha cedo com mensagem acionavel (como instalar/configurar/usar `--dry-run` ou desabilitar), sem rodar fases caras; testes de ausencia de binario/auth.
- **Criterios de aceite**:
  - `cli run` live sem executor disponivel falha cedo com acao clara (nao `SIMULATED_NO_EXECUTOR` tardio).
  - `cli run` live com executor fake/stub chega ao Gate 2/DELIVER no teste.
  - `cli run --dry-run` permanece inalterado.
  - Executor real/aplicador de fixture altera workspace de teste e produz `CodeDiff` valido.
  - Path traversal/absoluto/segredo => bloqueio fail-closed.
  - Pre-flight (`ruff`, `mypy`, `pytest`, secret scan, wiring, audit --contracts`) verde.

## Opcoes consideradas

| Opcao | Pros | Contras |
|---|---|---|
| A. Adapter OpenCode/harness (escolhida) | Fecha gap real do produto; usa harness existente; habilita live end-to-end | Acoplamento a ambiente/auth; precisa hardening de subprocesso/logs |
| B. Executor command/patch generico | Deterministico e facil de testar | Nao entrega o pedido "OpenCode/harness" desta IMP; pode adiar valor real |
| C. Interface + command apenas | Menor risco inicial | Mantem gap de OpenCode real; exigiria nova IMP |

## Consequencias

- Introduz fronteira explicita de execucao de codigo (superficie sensivel) — requer testes de seguranca.
- Exige decisao de configuracao/default: flag `--executor`, env/config e modo default (registrado como "default ligado", com fail-closed).
- `graph.run_pipeline`/`run_pipeline_loop` deixam de tratar "live sem executor" como caminho tardio simulado; passa a ser erro precoce acionavel ou execucao real.
- 6 elos obrigatorios: DTO/modelo, export `__all__`, CLI/parser/handler, refiner/capability wiring conforme aplicavel, wiring audit/reachability, disparo real no grafo/CLI.

## Plano de implementacao (pre-Gate 1)

1. Especificar contrato (`CodeExecutor` protocol/DTO de config + resultado) e validacao de paths/segredo.
2. RED: testes para fail-closed precoce, adapter OpenCode stub, diff->CodeDiff, path traversal, segredo, dry-run inalterado.
3. GREEN: adapter + wiring CLI/graph + coleta de diff.
4. Pre-flight completo + `audit --wiring --contracts --strict`.
5. Gate 2 com evidencias e PR.
