## Resumo

IMP-0134: adiciona modo opcional `CORP_PREPUSH_MODE=fast` no pre-push (blast radius + gates leves), mantendo default strict e CI strict obrigatoria.

- `git_hooks_installer.py`: `CORP_PREPUSH_MODE=fast` (opt-in) roda secret scan + `audit --contracts --contracts-scope push` + `audit --wiring --strict` + `test-surgical --base-branch ${CORP_PREPUSH_BASE_BRANCH:-main}`. Default/ausente = strict (`audit --strict --test-marker "not slow"` com `CORP_PREPUSH_WORKERS`/`CORP_TEST_TIMEOUT`) sem mudanca de comportamento.
- Testes: `tests/test_imp0134_prepush_fast_mode.py` (default strict preservado + branch fast + script canonico).
- Docs: `docs/RUNBOOK.md` (secao pre-push) documenta modo fast, default strict e que a CI continua strict.
- Backlog: IMP-0134 marcado como IMPLEMENTED.

## Risco / Tier

- Risco: LOW (hook opt-in; default inalterado; CI strict intacta)
- Tier: FAST

## Evidencias (RED/GREEN)

- RED: 3 testes falharam antes da mudanca (`CORP_PREPUSH_MODE`/`test-surgical` ausentes no hook).
- GREEN: `pytest tests/test_imp0134_prepush_fast_mode.py tests/test_proactive_pipeline.py -k "install_git_hooks or prepush or pre_push"` => 4 passed; `ruff check`/`ruff format` PASS.

## Gates / Pre-Flight

- `pytest` alvo PASS.
- `ruff check/format` PASS.
- CI esperada verde (Pre-Flight, Slow, Combined Coverage, Windows Smoke, Self-Healing).

## Rollback

Reverter o commit; reinstalar hooks (`python scripts/install_git_hooks.py`) para restaurar o script anterior. Default strict nao e afetado.
