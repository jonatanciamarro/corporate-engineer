# PR-CORP-090 -- feat(hooks): IMP-0082 -- PostCompact re-injetando o contexto do session_start

> **Branch**: `feat/IMP-0082-post-compact-context`
> **Base**: `main` (`daa3ff6`, merge do [PR #114](https://github.com/jonatanciamarro/corporate-engineer/pull/114))
> **Ref**: `ADR-067 §5`, `IMP-0082`
> **Status**: `IMPLEMENTED` (Gates auto-aprovados pelo usuário em 2026-12-14)
> **Data**: `2026-12-14`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0082` (incremento `PostCompact`) |
| Categoria | `AUTOMATION` |
| Título | Re-injetar o contexto do `session_start` depois da compactação (Claude Code + plugin OpenCode) |
| ADR | `ADR-067 §5` |
| Branch | `feat/IMP-0082-post-compact-context` |
| Risco | `LOW` (re-executa um hook existente; sem DTO/script novo) |

Fase 0 executada antes da implementação (`refiner -> contexto -> o-que-voce-faria
D3/CONFIRM -> mentor`, `PhaseContractAuditor` **PASS**). Gates 1/2 auto-aprovados.

## 2. Problema / Limitação Atual

A compactação de contexto resume a conversa e pode descartar o contexto derivado do
`state.md` (branch, onda, protocolo). O `PreCompact` já instrui o resumo, mas nada
garantia a re-injeção do contexto real depois que a compactação acontece.

## 3. Mudanças

1. **`.claude/settings.json`**: evento `PostCompact` (`matcher: auto|manual`) executando
   `harness_hook.py session_start` -- o contexto do turno é re-injetado no próximo prompt.
2. **`.opencode/plugins/corp-pipeline/index.js`**: assinatura do evento real
   `session.compaction.ended` disparando `session_start`; a saída entra no
   `pendingStopContext` (entregue no próximo prompt). Cleanup aborta as duas assinaturas
   (`controller` + `compactController`).
3. **Governança**: `ADR-067 §5` (entregue + justificativa do que fica fora), `state.md`,
   este documento.

## 4. TDD (RED → GREEN)

`tests/test_claude_hook_post_compact.py` (3 testes; RED 3/3 antes da implementação):
settings declaram `PostCompact` chamando `session_start`; o plugin assina
`session.compaction.ended` e despacha `session_start` nessa janela; o cleanup aborta a
assinatura. Wiring do plugin + `node --check` = 0: **12 passed**.

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| Smoke serial `-m "not slow"` | **672 passed** (669 do `mcp_tool` + 3 novos), 223 deselected, 153.24 s; 1 falha pré-existente (golden não-hermético ao artefato ONNX local, provada por A/B no PR #106 -- CI sem artefato passa) |
| `ruff check .` / `ruff format --check .` | **0 erros** / 373 arquivos formatados |
| `mypy .` | **0 erros** (197 arquivos) |
| `audit --wiring` / `--structure` / `--contracts` | **PASS** / **PASS** / **PASS** |
| `node --check` do plugin OpenCode | **0** |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: `.claude/settings.json`, plugin OpenCode, testes e governança.
- **Rollback**: revert do PR.
- **Fora de escopo com justificativa** (`ADR-067 §5`): `SessionEnd` (orçamento de 1,5 s total
  no harness -- o gate completo seria sempre morto); `SubagentStart/Stop`,
  `TaskCreated/Completed` (OpenCode só expõe `experimental.job.updated`, sem análogo fiel);
  `http`, empacotamento em plugin e locais de config extras.

## 7. Checklist

- [x] Fase 0 na ordem (contratos PASS); Gates auto-aprovados
- [x] TDD RED -> GREEN (3 testes novos; 12 no conjunto)
- [x] ADR-067 §5, state.md e este documento
- [x] Pre-Flight final (smoke serial 672 passed + 1 falha pré-existente; Ruff 0; Mypy 0 [197]; Wiring/Structure/Contracts PASS)
