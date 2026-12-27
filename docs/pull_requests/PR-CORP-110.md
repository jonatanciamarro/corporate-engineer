## Resumo

Contract-driven externo (`IMP-0126`, ADR-070, plano `docs/plans/PLAN-IMP-0126-mcp-hooks-contract.md`): manifesto consumidor versionado para o contrato MCP + hooks.

- `tests/contracts/mcp_consumer_contract.json`: declara 27 tools MCP (nome, mutating, required, props-chave) + 5 hooks vivos (evento, matcher, type, timeout, handler) + `mutating_tools_gated=[fix_auto]`.
- `tests/test_mcp_hooks_consumer_contract.py`: comparação bidirecional fail-closed contra `CorporateEngineerMCPServer().list_tools()` e `.agents/hooks.json` (ausência/drift/tool não declarada = FAIL).
- Sem dependência nova, sem `src/` novo.

## Evidências

- Fase 0/1: grill-me_v2 5 níveis (escopo MCP+hooks; manifesto consumidor; bidirecional anti-teatro; invariantes estruturais; fail-closed em `tests/contracts/`) + plan_v2 + dialética `VERIFIED` (0 vuln, LOW) + Gate 1 `CONFIRM`.
- RED: manifesto ausente → **3 failed** (fail-closed).
- GREEN: **3 passed**.
- Pre-flight: ruff 0; mypy 0 (215 source files); secret scan PASS; `audit --wiring --strict` PASS.
- Gate 2: `frontier-staff-advisor` = `CONFIRM`.

## Rollback

Remover `tests/contracts/mcp_consumer_contract.json` e `tests/test_mcp_hooks_consumer_contract.py`.
