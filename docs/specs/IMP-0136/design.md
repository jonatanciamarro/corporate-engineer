# IMP-0136 - Design (SDD)

## Contexto
ADR-071 define adapter OpenCode injetavel no `cli run` com coleta de diff pos-execucao e validacao de seguranca.

## Design
- Contrato: `CodeExecutor` (Protocol/callable) + `CodeExecutorConfig`/resultado tipado (Pydantic/frozen onde aplicavel).
- Adapter OpenCode: comando configuravel (default opencode), override por env/config, cwd=workspace, prompt/spec via arquivo temporario, timeout.
- Coleta de diff: snapshot/git diff do workspace apos execucao; normaliza para `list[CodeDiff]`.
- Validacoes: workspace-bound paths, secret scan em diff/arquivos alterados/logs sanitizados, exit code/timeout.
- Integracao:
  - `cli/commands/orchestrator.py`: flag `--executor`/config e injecao no `run_pipeline`.
  - `orchestrator/graph.py`: falha cedo quando live sem executor disponivel; passa executor ao loop.
  - `orchestrator/graph_phases.py`: usa executor; remove caminho tardio `SIMULATED_NO_EXECUTOR` para live sem executor (vira fail-closed precoce).
  - `eval/fixer.py` permanece como pos-passo.

## Seguranca
- Sem `shell=True`.
- Sem segredos no env/log.
- Bloqueio path traversal/absoluto/symlink escape.
- Secret scan no resultado.

## Observabilidade
- `details["code_executor"]` com kind, comando sanitizado, exit code, timeout, arquivos alterados.
