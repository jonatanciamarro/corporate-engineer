# ADR-073: Strict audit no grafo bloqueia contratos/estrutura/reachability (IMP-0137)

- **Status**: Aceito (Gate 1 confirmado)
- **Data**: 2026-12-30
- **Relacionado**: IMP-0137

## Contexto
`_run_audit_checks` cobria secret scan, wiring (sem reachability strict), pytest strict, scorecard e probes. ContractEnforcer e StructuralBudgetAuditor ficavam fora do fluxo run->Gate 2.

## Decisao
Em strict audit do grafo (compor checks expl?citos, sem duplicar pytest/secret):
- wiring audit com `strict_reachability=True`
- `run_structure_audit()` bloqueia em falha
- `ContractEnforcer.audit(scope="all")` filtrado ao set docs-safe (adr-integrity, registry-truth, agents-reachability, spec-traceability, threat-traceability, glossary-drift, encoding-hygiene, flaky-quarantine); BLOCK bloqueia, WARN reportado em details
- Escopos ruidosos no run local exclu?dos: branch-discipline/state-sync/pr-document/conventional-commit

## Consequencias
- Gate 2 recebe sinal de contratos/estrutura/reachability.
- Risco de falso bloqueio mitigado por sele??o de escopos e WARN n?o-bloqueante.
