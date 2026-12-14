# PR-CORP-089 -- feat(mcp,hooks): IMP-0082 -- Handler mcp_tool no Stop usando o Quality Gate do próprio projeto

> **Branch**: `feat/IMP-0082-mcp-tool-handler`
> **Base**: `main` (`730f520`, merge do [PR #113](https://github.com/jonatanciamarro/corporate-engineer/pull/113))
> **Ref**: `ADR-067 §5`, `IMP-0082`
> **Status**: `IMPLEMENTED` (Gates auto-aprovados pelo usuário em 2026-12-14)
> **Data**: `2026-12-14`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0082` (incremento `mcp_tool`) |
| Categoria | `AUTOMATION` / `INTEGRATION` |
| Título | Handler `mcp_tool` do Claude Code chamando a MCP tool de quality gate do próprio servidor |
| ADR | `ADR-067 §5` |
| Branch | `feat/IMP-0082-mcp-tool-handler` |
| Risco | `LOW` (tool read-only adicional; handler de Stop com `onFailure: continue`) |

Fase 0 executada antes da implementação (`refiner -> contexto -> o-que-voce-faria
D3/CONFIRM -> mentor`, `PhaseContractAuditor` **PASS**). Gates 1/2 auto-aprovados.

## 2. Problema / Limitação Atual

O Claude Code suporta handlers `mcp_tool`, mas nenhuma MCP tool deste projeto
devolvia JSON de hook válido -- então o handler ficava inútil (o resultado seria
rejeitado pela validação de schema). Faltava uma tool que traduzisse o fast
quality gate para o contrato de decisão de hook, permitindo ao Stop manter o
agente trabalhando quando o gate falha.

## 3. Mudanças

1. **`mcp/tool_specs.py`**: nova `MCPServerToolSpec` read-only
   `hook_quality_gate` (`include_secret_scan`, `include_wiring`).
2. **`mcp/tool_handlers.py`** (Quality mixin): `_tool_hook_quality_gate` reusa
   `_tool_quality_gate` e traduz: `{}` quando `passed`; `{"decision": "block",
   "reason": "Corp-Pipeline quality gate failed: ..."}` quando secret scan ou
   wiring falham.
3. **`mcp/server.py`**: registro `hook_quality_gate` no catálogo de handlers.
4. **`.claude/settings.json`**: `Stop` ganha o handler
   `{"type": "mcp_tool", "server": "corporate-engineer", "tool": "hook_quality_gate",
   "input": {"include_wiring": true}, "onFailure": "continue"}` ao lado do
   turnover gate (paralelos; falha do handler não bloqueia).
5. **`tests/golden/mcp_tool_catalog.json`**: regenerado deliberadamente
   (`registered_tools` e `tools` ordenados com `hook_quality_gate`).
6. **Governança**: `ADR-067 §5`, `state.md` (branch/onda, `25` tools MCP),
   este documento.

## 4. TDD (RED → GREEN)

`tests/test_claude_hook_mcp_tool.py` (4 testes; RED 4/4 antes da implementação):

- tool registrada, read-only e visível no catálogo do servidor;
- gate saudável em workspace temporário -> `{}` (sem decisão);
- workspace com segredo sintético (montado por concatenação) -> `decision: block`
  com `secret_scan` no motivo;
- `Stop` do `.claude/settings.json` declara o handler `mcp_tool` apontando para
  `corporate-engineer`/`hook_quality_gate`.

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| Smoke serial `-m "not slow"` | **669 passed** (665 do `PreCompact` + 4 novos), 223 deselected, 121.31 s; 1 falha pré-existente (golden não-hermético ao artefato ONNX local, provada por A/B no PR #106 -- CI sem artefato passa) |
| `ruff check .` / `ruff format --check .` | **0 erros** / 371 arquivos formatados |
| `mypy .` | **0 erros** (196 arquivos) |
| `audit --wiring` / `--structure` / `--contracts` | **PASS** / **PASS** / **PASS** |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: `mcp/{tool_specs,tool_handlers,server}.py` (tool aditiva),
  `.claude/settings.json`, golden do catálogo, testes e governança.
- **Rollback**: revert do PR restaura o catálogo de 24 tools e o Stop anterior.
- **Riscos**: o `mcp_tool` exige o servidor MCP conectado na sessão do harness
  (declarado em `.mcp.json`); se desconectado, `onFailure: continue` mantém o
  fluxo normal sem bloquear.

## 7. Checklist

- [x] Fase 0 na ordem (contratos PASS); Gates auto-aprovados
- [x] TDD RED -> GREEN (4 testes novos)
- [x] Golden do catálogo MCP regenerado deliberadamente
- [x] ADR-067 §5, state.md e este documento
- [x] Pre-Flight final (smoke serial 669 passed + 1 falha pré-existente; Ruff 0; Mypy 0 [196]; Wiring/Structure/Contracts PASS)
