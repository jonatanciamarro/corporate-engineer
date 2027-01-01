## Resumo

IMP-0142 (P0-1, MVP): adiciona `corp init` / `python -m corporate_engineer.cli init` para bootstrap de governanca em repos alvo.

- Detecta stack (Python/Node/TS/Go/Java/Kotlin/Rust/CSharp/PHP/generic) e gera `.corp/config.json` + `.corp/baseline.md` (nao muta codigo-fonte).
- `--dry-run` mostra acoes planejadas sem criar arquivos.
- Modo padrao `advisory` (nao intrusivo); suporta `guarded|strict` no config.
- Instala hooks apenas se `.git` existe e `--no-install-hooks` nao foi passado.
- Modulos conectados: CLI (`init` parser/handler), refiner mapping, wiring allowlist (OFFLINE_TOOL).

## Risco / Tier

- Risco: MEDIUM (novo comando/arquivos de config em repo alvo)
- Tier: MEDIUM

## Evidencias (RED/GREEN)

- RED: `tests/test_imp0142_corp_init.py` falhou antes da implementacao (modulo ausente / schema).
- GREEN: `pytest tests/test_imp0142_corp_init.py` => 3-4 passed (dry-run sem side effects, cria config+baseline, idempotente, CLI handler/parser).

## Gates / Pre-Flight

- `pytest` alvo PASS.
- `ruff check/format` PASS.
- `audit --wiring`/`--contracts` a validar no CI/pre-push.

## Rollback

Reverter o commit. Nenhuma migracao; arquivos `.corp/` sao locais ao repo alvo e podem ser removidos.
