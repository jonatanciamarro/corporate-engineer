# ADR-076: BDD/ATDD execut?vel na Fase 2 para MEDIUM/HIGH (IMP-0140)

- **Status**: Aceito (Gate 1 confirmado)
- **Data**: 2026-12-30
- **Relacionado**: IMP-0140

## Contexto
ADR-068/IMP-0124 exige BDD/ATDD para MEDIUM/HIGH, mas `run_tdd_phase` ignorava `.feature`/`step_defs` e o `spec_scaffold` read-only s? existia na CLI.

## Decisao
- Novo `bdd_tdd_details()` em `quality/spec_scaffold.py` (read-only): usa `scan_spec_scaffold` para REQ IDs e descobre `.feature` em `tests/features/` que mencionem ticket/REQ.
- `run_tdd_phase`: em MEDIUM/HIGH, publica `details["bdd"]`/`details["spec_scaffold"]`; feature aplic?vel vira alvo do RED (`step_tdd`) e entra em `test_files`.
- Sem feature aplic?vel em MEDIUM/HIGH: warning expl?cito em `details["bdd"]["warning"]` (Gate 1: avisar, n?o bloquear).
- LOW: fast-path inalterado (`required=False`).
- Nenhum codegen: scaffold permanece read-only no grafo.

## Consequencias
- Crit?rios de aceite em Gherkin passam a ser executados no pipeline real quando existem.
- Golden dry-run ganha as chaves `bdd`/`spec_scaffold` em details.
