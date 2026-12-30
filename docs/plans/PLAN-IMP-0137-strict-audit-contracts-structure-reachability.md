# PLAN IMP-0137 - Contratos/estrutura/reachability no strict audit

## Escopo
- `orchestrator/graph_phases.py`: strict wiring reachability + structure audit + ContractEnforcer docs-safe.
- Testes: 4 RED/GREEN (contract block, structure block, reachability strict arg, fast-path no block).

## Rollback
Reverter commit.
