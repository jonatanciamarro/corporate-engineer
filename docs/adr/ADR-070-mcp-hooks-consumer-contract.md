# ADR-070: Contract-Driven Externo — Manifesto Consumer/Provider MCP + Hooks (`IMP-0126`)

- **Status**: Aceito (Accepted) — síntese do `grill-me_v2` (5 níveis) em 2026-12-26; plano em `docs/plans/PLAN-IMP-0126-mcp-hooks-contract.md`
- **Data**: 2026-12-26
- **Autores / Decisores**: Engenheiro Responsável (grill-me_v2) & Corp-Pipeline Master Orchestrator

## Contexto e Drivers de Decisão

`audit --wiring` prova fiação, mas não o contrato visto pelo consumidor externo: o schema publicado das 27 tools MCP (`CorporateEngineerMCPServer.list_tools()` / `TOOL_SPECS`) e a forma dos 5 hooks vivos (`.agents/hooks.json`). Renomear campo/arg/tool/hook quebra o harness em runtime.

## Opções consideradas

| Opção | Prós | Contras |
|---|---|---|
| **A. Manifesto consumidor versionado + teste bidirecional (recomendada)** | Degrau 0, offline, sem dep; detecta quebra e tool não declarada; diff claro | Requer atualizar manifesto em mudança intencional |
| B. Snapshot auto-gerado | Barato | Teatro: espelha o código e é atualizado junto da quebra |
| C. Pact/lib externa | Semântica rica | Dependência/complexidade desproporcionais ao piloto |

## Decisão (grill-me_v2)

1. **Escopo (N1)**: 27 tools MCP + 5 hooks vivos (evento/matcher/timeout/handler). Plugin V2 coberto pela paridade já testada.
2. **Arquitetura (N2)**: manifesto JSON versionado declarando o contrato que consumidores usam; teste compara saída real (`list_tools()`, `hooks.json`) contra o manifesto.
3. **Anti-teatro (N3)**: cobertura **bidirecional** — falha se o real não satisfaz o manifesto OU se tool/hook registrado não está declarado no manifesto. Mudança intencional = atualiza manifesto no mesmo PR.
4. **Segurança/estabilidade (N4)**: invariantes estruturais (nome, `inputSchema`/required/props-chave, mutating; hook evento+matcher+type+timeout+nome do handler). Sem comando shell completo, sem segredo/caminho absoluto.
5. **Rollout (N5)**: manifesto em `tests/contracts/` versionado; teste na suíte padrão, ausência/divergência = FAIL (fail-closed).

## Consequências

- `tests/contracts/mcp_consumer_contract.json` + `tests/test_mcp_hooks_consumer_contract.py`.
- Mudança de contrato MCP/hook passa a exigir atualização explícita do manifesto (revisável no PR).
- Sem módulo `src/` novo; sem dependência nova. Rollback = remover manifesto + teste.
