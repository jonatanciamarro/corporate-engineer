# PLAN IMP-0138 - Phase-contract audit no run real

## Escopo
- `orchestrator/graph.py`: capture() no run_pipeline + helper em `phase_outcomes.py` (`build_initial_run_details`, `phase_contract_violation_report`).
- `orchestrator/graph_phases.py`: bloqueio antes do Gate 2 em VIOLATION.
- Testes: captura popula details; violacao bloqueia Gate 2.

## Rollback
Reverter commit.
