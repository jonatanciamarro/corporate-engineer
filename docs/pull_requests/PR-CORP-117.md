## Resumo
IMP-0139: strict-audit default ON no `cli run` (live), opt-out `--no-strict-audit`, dry-run default fast; `_run_audit_checks` usa `resolve_test_timeout(default_timeout=DEFAULT_FULL_SUITE_TIMEOUT_SECONDS)`.

## Risco / Tier
- Risco: MEDIUM (gate behavior)
- Tier: MEDIUM

## Evidencias (RED/GREEN)
- RED: tests novos falharam (default false/sem timeout).
- GREEN: 5 passed em `tests/test_imp0139_strict_audit_default.py`.

## Gates / Pre-Flight
- ruff/mypy PASS (arquivos tocados)
- pytest alvo PASS
- wiring/contracts esperados verdes no pre-push

## Rollback
Reverter commit.
