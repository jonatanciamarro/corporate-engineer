# ADR-072: Strict audit default na CLI e timeout coerente no grafo (IMP-0139)

- **Status**: Aceito (Gate 1 confirmado)
- **Data**: 2026-12-30
- **Relacionado**: IMP-0139

## Contexto
`run_pipeline` defaulta `strict_audit=True`, mas `cli run` defaulta `False` (`--strict-audit` store_true + `getattr(..., False)`), deixando o AUDIT sem suite/wiring/scorecard bloqueante. `_run_audit_checks` chama `run_tests()` sem timeout (default 120s), insuficiente para suite ~326s (audit strict usa 900s).

## Decisao
- CLI: `strict_audit` default **ON** para runs live; `--no-strict-audit` para opt-out explicito; `--strict-audit` mantido por compatibilidade.
- Dry-run: default **fast** (strict OFF) para simula??o r?pida; `--strict-audit` pode ser passado explicitamente.
- Grafo: `_run_audit_checks` usa `resolve_test_timeout(default_timeout=DEFAULT_FULL_SUITE_TIMEOUT_SECONDS)` e aceita `test_marker` opcional.
- Sem quebra de API; `--dry-run` preservado.

## Consequencias
- Runs live ficam mais rigorosos/lentos por padr?o (mitigado por `--no-strict-audit` e marker).
- Menos falso verde por timeout 120s.
