# PR-CORP-071 -- refactor(mcp): IMP-0071 -- Registry de handlers por domínio no MCP server (ADR-061)

> **Branch**: `feat/IMP-0071-mcp-server-registry`
> **Base**: `main` (`e798c1e`, pós-merge `PR #85`)
> **ADR**: `docs/adr/ADR-061-god-file-decomposition-and-structural-budget.md`
> **Data**: `2026-12-12`
> **Pre-Flight**: `APPROVED (audit --strict PASS | 781 tests collected | Ruff 0 | Mypy 0 [164] | Secrets 0 | audit --wiring --strict PASS | reachability 55 modules 0 orphans)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0071` |
| Categoria | `MAINTAINABILITY` / `ARCHITECTURE` / `SECURITY` |
| Título | Decomposição do `mcp/server.py` (registry de handlers por domínio) |
| ADR | `ADR-061` |
| Branch | `feat/IMP-0071-mcp-server-registry` |
| Risco | `HIGH` (fronteira de confiança do sistema e maior superfície de dispatch) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Suíte completa (`audit --strict`) | PASS | `781` testes coletados, execução completa PASS |
| Ruff check / format | PASS | `All checks passed!` |
| Mypy | PASS | `0 issues` em `164` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Wiring / Reachability | PASS | strict PASS; `55` módulos, `0` órfãos, `0` CLI-only |

## 3. Resumo das Mudanças

1. **`mcp/tool_specs.py` (novo)**: catálogo imutável `TOOL_SPECS` (25 specs) e
   `ToolHandler` como `Protocol` público.
2. **`mcp/tool_handlers.py` (novo)**: 27 handlers distribuídos em mixins de domínio
   (`_QualityToolHandlers`, `_OrchestratorToolHandlers`, `_RagToolHandlers`,
   `_SystemOneToolHandlers`, `_EvalToolHandlers`, `_McpHubToolHandlers`) sobre
   `_ToolHandlerBase`, com o registry composto `CorporateToolHandlers`. A divisão foi
   forçada pelo próprio orçamento estrutural (classe única com 29 métodos > 15).
3. **`mcp/server.py` 1390 → 436 LOC**: permanecem protocolo JSON-RPC, dispatch,
   validação de envelope, confinamento de path, capacidades e prompts curados.
4. **Catálogo idêntico**: `CorporateEngineerMCPServer` herda o registry e continua
   expondo exatamente as mesmas 24 tools.
5. **Migração de 8 testes** de `server._TOOL_SPECS` para `tool_specs.TOOL_SPECS`.

## 4. TDD & Evidências

- `tests/test_mcp_server_decomposition.py` (5 testes RED→GREEN): ratchet de LOC/métodos,
  módulos de domínio conectados, contrato do catálogo (golden compartilhado com `IMP-0070`),
  confinamento de path no núcleo.
- Red Team (`dialectic`): `VERIFIED` com execução da Chaos Matrix.

## 5. Riscos & Rollback

- **Riscos**: quebra do catálogo/JSON-RPC exposto ao harness -- mitigado pelo contract test
  do catálogo e pela suíte MCP completa.
- **Rollback**: `git revert` do PR; `tool_handlers`/`tool_specs` são internos ao pacote `mcp`.

## 6. Checklist

- [x] TDD RED→GREEN
- [x] Pre-Flight completo (`audit --strict`)
- [x] `audit --wiring --strict` + reachability
- [x] `state.md` e backlog atualizados
