## Resumo
IMP-0137: strict audit do grafo passa a bloquear por `run_structure_audit()`, ContractEnforcer docs-safe (adr/registry/reachability/spec/threat/glossary/encoding/flaky) e wiring com `strict_reachability=True`.

## Risco / Tier
- Risco: HIGH
- Tier: HIGH

## Evidencias (RED/GREEN)
- RED: 4 testes falharam antes da implementa??o.
- GREEN: 4 passed em `tests/test_imp0137_strict_audit_contracts.py`; 5 passed em `tests/test_imp0139_strict_audit_default.py`; 10 passed no conjunto alvo.

## Gates / Pre-Flight
- ruff PASS
- pytest alvo PASS
- contratos/wiring no pre-push

## Rollback
Reverter commit.
