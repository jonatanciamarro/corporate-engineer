# Design — IMP-0125

- Checker read-only `_check_spec_traceability` em `ContractEnforcer` (sem módulo novo).
- `_SCOPES["docs"]` e `_SCOPES["all"]` incluem `spec-traceability`.
- Matching determinístico por regex `REQ-IMP-\d{4}-\d{2}` (Degrau 0): requisitos definidos em `requirements.md` × citações em `tests/**/*.py`.
- Severidade: órfãos/duplicado/caminho absoluto = `WARN` (ratchet); segredo na spec = `BLOCK`.
- Bump estrutural justificado: `ContractEnforcer` +1 método (17→18) no baseline.
