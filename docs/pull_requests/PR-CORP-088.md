# PR-CORP-088 -- feat(hooks): IMP-0082 -- PreCompact preservando o contexto do state.md

> **Branch**: `feat/IMP-0082-precompact-context`
> **Base**: `main` (`744fdc6`, merge do [PR #112](https://github.com/jonatanciamarro/corporate-engineer/pull/112))
> **Ref**: `ADR-067 §5`, `IMP-0082`
> **Status**: `IMPLEMENTED` (Gates auto-aprovados pelo usuário em 2026-12-14)
> **Data**: `2026-12-14`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0082` (incremento `PreCompact`) |
| Categoria | `AUTOMATION` |
| Título | Preservar o contexto do projeto (branch/onda do `state.md`) quando o harness compacta |
| ADR | `ADR-067 §5` |
| Branch | `feat/IMP-0082-precompact-context` |
| Risco | `LOW` (texto injetado no resumo; nenhum módulo/script novo; sem dispatch) |

Fase 0 executada antes da implementação: `refiner -> contexto -> o-que-voce-faria
(D3/CONFIRM) -> mentor`, `PhaseContractAuditor` **PASS** (0 violações).

## 2. Problema / Limitação Atual

No `PreCompact`, o Claude Code usa o stdout em texto puro do hook como instruções
para o resumo de compactação. Sem esse hook, a compactação podia descartar a
branch/onda ativa e os gates pendentes registrados no `state.md` -- exatamente o
contexto que o Corp-Pipeline exige manter para continuidade de sessão.

## 3. Mudanças

1. **`harness_hook.py`**: `build_output` trata `PreCompact` localmente via
   `_format_pre_compact()` -- lê a linha `Branch Ativa` do `state.md` (workspace
   resolvido pelo próprio adapter) e devolve um lembrete em texto puro
   (<=1000 chars) para o resumo preservar branch/onda, gates pendentes e
   trabalho não commitado. Sem `state.md`, devolve só o lembrete; nunca levanta.
   Nenhum hook do pipeline é despachado (`run_pipeline_hook` não é chamado).
2. **`.claude/settings.json`**: evento `PreCompact` (`matcher: "auto|manual"`)
   com a cadeia de interpretadores padrão.
3. **Governança**: `ADR-067 §5`, `state.md`, este documento.

## 4. TDD (RED → GREEN)

`tests/test_claude_hook_precompact.py` (3 testes; RED com 3 falhas):
saída em texto puro (não JSON) contendo `state.md` e a branch marcada, sem
chamar `run_pipeline_hook` (monkeypatch que explode se chamado), limite de
tamanho, tolerância a `state.md` ausente e declaração do evento no settings.
Conjunto dos hooks/adapters: **49 passed**.

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| Smoke serial `-m "not slow"` | **665 passed** (662 da Onda 3 + 3 novos), 223 deselected, 129.07 s; 1 falha pré-existente (golden não-hermético ao artefato ONNX local, provada por A/B no PR #106 -- CI sem artefato passa) |
| `ruff check .` / `ruff format --check .` | **0 erros** / 369 arquivos formatados |
| `mypy .` | **0 erros** (195 arquivos) |
| `audit --wiring` / `--structure` / `--contracts` | **PASS** / **PASS** / **PASS** |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: `harness_hook.py`, `.claude/settings.json`, testes e governança.
- **Rollback**: revert do PR restaura a Onda 3.
- **Remanescente** (`ADR-067 §5`): `SessionEnd`/`PostCompact`/`SubagentStart/Stop`/
  `TaskCreated/Completed` (hooks novos + `hooks.json` + paridade do plugin OpenCode),
  `mcp_tool` (MCP tool que devolva JSON de hook válido), `http`, empacotamento em
  plugin e locais de config adicionais.

## 7. Checklist

- [x] Fase 0 na ordem (contratos PASS); Gates auto-aprovados
- [x] TDD RED -> GREEN (3 testes novos; 49 no conjunto)
- [x] ADR-067 §5, state.md e este documento
- [ ] Pre-Flight final (suíte ampla, Ruff, Mypy, Secrets, Wiring/Structure/Contracts)
