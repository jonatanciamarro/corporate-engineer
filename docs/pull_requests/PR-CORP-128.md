## Resumo

IMP-0143 (P0-2): aplica modos `advisory|guarded|strict` em hooks/gates reais.

- `load_enforcement_mode()` (IMP-0143): resolve modo por `CORP_ENFORCEMENT_MODE` > `.corp/config.json` > default `strict` (fail-closed).
- `tool_security_guard.evaluate_tool_security`: aceita `workspace_root`, retorna `mode/risk` e aplica matriz:
  - HIGH (segredo/comando destrutivo): **bloqueia em todos os modos** (safety floor).
  - MEDIUM (force-push / skip-verification / permissao ampla): bloqueia em `guarded/strict`; warn+allow em `advisory`.
- `pre_tool_security_guard.py` (hook): passa `workspace_root` para avaliação.
- `git_hooks_installer.py` pre-push: advisory = checks não bloqueantes (warn); guarded = fast; strict = comportamento atual. Default strict.

## Risco / Tier

- Risco: MEDIUM
- Tier: MEDIUM
- Rollback: reverter commit; default permanece `strict`.

## Evidencias

- RED/GREEN: `tests/test_imp0143_enforcement_modes.py` => 9 passed.
- Regressao: `tests/test_imp0142_corp_init.py` + `tests/test_imp0134_prepush_fast_mode.py` + imp0143 => 22 passed.
- `ruff check` PASS (arquivos alterados).
- `audit --wiring`/pre-push: validar no CI/PR.

## Gates / Pre-Flight

- Testes alvo PASS.
- Pre-push strict smoke sera executado no push.
