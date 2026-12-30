## Resumo

Implementa `IMP-0136` (P0): executor OpenCode injetavel no `cli run` para fechar o gap live (Fase 0 -> Gate 2).

- Novo `src/corporate_engineer/orchestrator/code_executor.py`: contrato `CodeExecutor`, `OpenCodeExecutorConfig`, adapter `OpenCodeExecutor` (default ligado), `resolve_code_executor`.
- `cli run`: novo `--executor` (default `opencode`, `none` desabilita); resolve executor antes do pipeline; falha acionavel quando indisponivel.
- `graph.run_pipeline`: live sem executor (`None`) falha cedo com `action_required` (status `FAILED`, fase `PLANNING`), sem `SIMULATED_NO_EXECUTOR` tardio.
- `graph._run_implement_phase`: nao invoca executor em `--dry-run`; executor chamado apenas em live.
- `graph_phases`: captura erro de executor e retorna falha fail-closed com diagnostico.
- Seguranca: path workspace-bound (bloqueio traversal/absoluto/symlink escape), secret scan no diff/conteudo alterado, sanitizacao de logs, timeout, sem `shell=True`.
- Artefatos: ADR-071, plan, spec SDD `docs/specs/IMP-0136/` (REQ-IMP-0136-01..06).

Inclui tambem a base de `docs/imp-0136-0141-pipeline-gaps` (PR #114) com o registro das propostas IMP-0136..0141.

## Risco / Tier

- Risco: HIGH (superficie de execucao de codigo/subprocesso no pipeline).
- Tier: HIGH (mudanca em orquestrador/CLI/contrato de execucao; exige TDD + contratos + wiring + gates).

## Evidencias de teste (RED/GREEN)

- RED (contrato novo): `test_imp0136_opencode_executor.py` criado com REQ-IMP-0136-01..06 (falha precoce, fake executor ate Gate 2, dry-run sem invocar executor, path traversal, segredo no diff, timeout/exit non-zero, resolve default opencode).
- GREEN: `7 passed` em `tests/test_imp0136_opencode_executor.py`.
- Regressao alvo: `18 passed` em `tests/test_runtime_honesty_and_wiring.py` (teste de no-executor atualizado para fail-closed precoce; dry-run/live com executor preservados).
- Suites focadas: `25 passed, 0 failed`.

## Gates / Pre-Flight

- `ruff check` (arquivos tocados): PASS.
- `mypy` (arquivos tocados): PASS.
- `pytest` focado (25 testes): PASS.
- `audit --wiring`: PASS (modulo conectado).
- `audit --contracts`: PASS (WARNs pre-existentes em ADRs/PRs antigos).
- Secret scan: 0 vazamentos (via audit/wiring).

## Rollback

Reverter commit(s) da branch. Sem migracao. Rollback seguro: `--dry-run` preservado; `--executor none` desabilita execucao; default pode ser revertido para opt-in se necessario.