## Resumo
IMP-0141: `AnticipationPlan.dialectical_result` como fonte unica; Fase 0 roda o loop 1x e `run_planning_dialectic_phase` reutiliza nas Fases 1.5-1.7 (fallback coordinator 1x em LOW/custom).

## Risco / Tier
- Risco: MEDIUM
- Tier: MEDIUM

## Evidencias (RED/GREEN)
- RED: spy contou 2 chamadas a `run_dialectical_loop` no run.
- GREEN: 1 passed em `tests/test_imp0141_dedupe_dialectical.py`; golden/graph-decomposition, runtime-honesty, IMP-0138, hooks e IMP-0137/0139 verdes (24+17).

## Gates / Pre-Flight
- ruff PASS nos arquivos tocados
- pytest alvo PASS

## Rollback
Reverter commit.

