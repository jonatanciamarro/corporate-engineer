# PLAN IMP-0139 - Strict audit default + timeout coerente

## Escopo
- `cli/commands/orchestrator.py`: parser default ON, `--no-strict-audit`, compat `--strict-audit`, dry-run default fast.
- `orchestrator/graph_phases.py`: `run_tests(timeout=resolve_test_timeout(default_timeout=DEFAULT_FULL_SUITE_TIMEOUT_SECONDS), marker=...)`.
- `orchestrator/graph.py`/API: manter compat.
- Testes: parser/handle_run, graph audit usa timeout/marker, dry-run default.

## TDD
1. RED: testes de parser/default/opt-out/dry-run e de chamada run_tests com timeout.
2. GREEN: implementar m?nimo.
3. Pre-flight: ruff/mypy/pytest/wiring/contracts.

## Risco
MEDIUM (comportamento de gate). Rollback: reverter commit.
