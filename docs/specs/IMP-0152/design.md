# Design IMP-0152

- Modulo: `src/corporate_engineer/quality/traceability_matrix.py` com DTOs Pydantic v2 frozen
  (`RequirementTrace`, `TraceabilityGap`, `TraceabilityMatrix`) e funcoes puras
  `build_traceability_matrix(workspace_root, ticket=None)` e `render_traceability_markdown(matrix)`.
- Fontes lidas: `docs/specs/*/requirements.md` (REQ IDs + linha `Risco: LOW|MEDIUM|HIGH`),
  `design.md`/`tasks.md` (paths `src/**/*.py` citados), `tests/**/*.py` (citacoes REQ),
  `tests/features/*.feature` (cenarios BDD por REQ ou ticket), `docs/pull_requests/PR-*.md`
  (mencoes ao ticket/REQ). Saida usa somente paths relativos POSIX.
- Regra: MEDIUM/HIGH exige teste citado ou cenario BDD; LOW sem evidencia fica `NOT_REQUIRED`.
- CLI: `src/corporate_engineer/cli/commands/traceability.py`, subcomando `traceability`,
  registrado em `cli/parser.py` e `cli/main.py`; exit 0 PASS, 1 gaps, 2 erro de entrada.
- Contrato: `check_traceability_matrix` em `quality/traceability_contracts.py`, exposto como
  `req-traceability` nos escopos `docs` e `all` de `ContractEnforcer` (`BLOCK` por gap).
- Wiring/reachability: export em `quality/__init__.py`, mapeamento no dominio `quality` do
  Prompt Refiner, allowlist `DEFAULT_OFFLINE_TOOL_ALLOWLIST` justificada (renderer read-only
  alcancavel via CLI e contrato).
- Testes: `tests/test_imp0152_traceability_matrix.py` + feature BDD
  `tests/features/imp0152_traceability_matrix.feature` + `tests/step_defs/test_traceability_matrix_steps.py`.
- PR doc de exemplo: `docs/pull_requests/PR-CORP-136.md`.
