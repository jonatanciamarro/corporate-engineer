# PLAN IMP-0141 - Dedupe do loop dial?tico

## Escopo
- `models/orchestration.py`: `AnticipationPlan.dialectical_result` opcional.
- `orchestrator/anticipator.py`: popular campo na Fase 0.
- `orchestrator/graph_phases.py`: reutilizar resultado; fallback coordinator 1x.
- Teste spy: `run_dialectical_loop` 1x por run MEDIUM/HIGH + vereditos consistentes.

## Rollback
Reverter commit.
