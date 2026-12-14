# PR-CORP-087 -- feat(hooks): IMP-0082 -- Onda 3 da Paridade com os Hooks do Claude Code (Recursos de Handler)

> **Branch**: `feat/IMP-0082-claude-hooks-parity-onda3`
> **Base**: `main` (`92c7e99`, merge do [PR #111](https://github.com/jonatanciamarro/corporate-engineer/pull/111))
> **Ref**: `ADR-067 §5`, `IMP-0082`
> **Status**: `IMPLEMENTED` (Gates 1/2 auto-aprovados pelo usuário em 2026-12-14)
> **Data**: `2026-12-14`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0082` (Onda 3) |
| Categoria | `AUTOMATION` |
| Título | Recursos de handler na paridade dos hooks Claude Code (`async`, `terminalSequence`) |
| ADR | `ADR-067 §5` |
| Branch | `feat/IMP-0082-claude-hooks-parity-onda3` |
| Risco | `LOW` (async em hooks pós-execução e um evento display-only; nenhum módulo/script novo) |

Fase 0 executada antes da implementação (`refiner -> contexto -> o-que-voce-faria
D3/CONFIRM -> mentor`, `PhaseContractAuditor` PASS). Gate 1 e Gate 2 auto-aprovados
pelo usuário.

## 2. Problema / Limitação Atual

Após as Ondas 1–2, faltavam recursos de handler do contrato oficial: hooks
pós-execução síncronos (o healer bloqueia o turno), nenhum uso de
`terminalSequence` (notificações sem TTY) e nenhum evento `Notification`.

## 3. Mudanças

1. **`.claude/settings.json`**: `"async": true` nos handlers `PostToolUse` e
   `PostToolUseFailure`; novo evento `Notification` (display-only) chamando o adapter.
2. **`harness_hook.py`**: `Notification` é tratado **localmente** por
   `_format_notification()` (`{"terminalSequence": "\u0007"}`, BEL na allowlist do
   harness) e **não** despacha hook do pipeline — nenhum script ou módulo novo,
   reachability inalterado.
3. **Governança**: `ADR-067 §5` (Onda 3 entregue + follow-ups restantes),
   `state.md`, este documento.

## 4. TDD (RED → GREEN)

`tests/test_claude_hook_parity_wave3.py` (5 testes; RED com 4 falhas antes da
implementação): `async` nos dois eventos pós-execução; `Notification` declarado;
`build_output` do `Notification` retorna o BEL **sem** chamar `run_pipeline_hook`
(monkeypatch que explode se chamado); `format_output` do BEL; e um evento comum
(`SessionStart`) continua despachando normalmente. Conjunto das três ondas +
adapters: **46 passed**.

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| Smoke serial `-m "not slow"` | **662 passed** (657 da Onda 2 + 5 novos), 223 deselected, 135.19 s; 1 falha pré-existente (golden não-hermético ao artefato ONNX local, provada por A/B no PR #106 -- CI sem artefato passa) |
| `ruff check .` / `ruff format --check .` | **0 erros** / 367 arquivos formatados |
| `mypy .` | **0 erros** (194 arquivos) |
| `audit --wiring` / `--structure` / `--contracts` | **PASS** / **PASS** / **PASS** |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: `.claude/settings.json`, `harness_hook.py`, testes e governança.
- **Rollback**: revert do PR restaura a Onda 2.
- **Escopo honesto remanescente** (`ADR-067 §5`): `SessionEnd`/`PreCompact`/`PostCompact`/
  `SubagentStart/Stop`/`TaskCreated/Completed` exigem hooks novos (+ `hooks.json` e paridade
  do plugin OpenCode); `mcp_tool` exige MCP tool que devolva JSON de hook válido; `http`,
  empacotamento em plugin e locais de config adicionais ficam para depois.

## 7. Checklist

- [x] Fase 0 na ordem (contratos PASS); Gates 1/2 auto-aprovados pelo usuário
- [x] TDD RED -> GREEN (5 testes novos; 46 no conjunto)
- [x] ADR-067 §5, state.md e este documento
- [x] Pre-Flight final (smoke serial 662 passed + 1 falha pré-existente; Ruff 0; Mypy 