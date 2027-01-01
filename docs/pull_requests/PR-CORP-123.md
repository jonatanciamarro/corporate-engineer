## Resumo
IMP-0140: Fase 2 (TDD) usa `bdd_tdd_details()` (spec_scaffold read-only) para MEDIUM/HIGH: publica `details["bdd"]`/`details["spec_scaffold"]`, inclui `.feature` aplic?vel no alvo RED e em `test_files`, e avisa explicitamente quando BDD exigido est? ausente. LOW inalterado.

## Risco / Tier
- Risco: MEDIUM
- Tier: MEDIUM

## Evidencias (RED/GREEN)
- RED: 3 testes falharam antes (sem details bdd/alvo BDD).
- GREEN: 3 passed em `tests/test_imp0140_bdd_tdd_phase.py`; bdd_wiring + graph-decomposition (golden atualizado: +`bdd`/`spec_scaffold`) + IMP-0141 verdes.

## Gates / Pre-Flight
- ruff PASS nos arquivos tocados
- pytest alvo PASS

## Rollback
Reverter commit.
