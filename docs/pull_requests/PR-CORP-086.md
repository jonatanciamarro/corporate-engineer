# PR-CORP-086 -- feat(hooks): IMP-0082 -- Onda 2 da Paridade com os Hooks do Claude Code (Eventos e Contrato)

> **Branch**: `feat/IMP-0082-claude-hooks-parity-onda2`
> **Base**: `main` (`79adbe4`, merge do [PR #110](https://github.com/jonatanciamarro/corporate-engineer/pull/110))
> **Ref**: `ADR-067 §5`, `IMP-0082`, [ANALYSIS-CLAUDE-HOOKS-PARITY](docs/plans/ANALYSIS-CLAUDE-HOOKS-PARITY.md)
> **Status**: `IMPLEMENTED` (aguardando merge)
> **Data**: `2026-12-14`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0082` (Onda 2) |
| Categoria | `AUTOMATION` / `SECURITY` |
| Título | Cobertura de eventos e contrato na paridade dos hooks Claude Code |
| ADR | `ADR-067 §5` |
| Branch | `feat/IMP-0082-claude-hooks-parity-onda2` |
| Risco | `MEDIUM` (novos eventos no guard e mudanças no contrato de saída do adapter) |

Fase 0 executada antes da implementação: `refiner -> contexto -> o-que-voce-faria
(D3/CONFIRM) -> mentor`, `PhaseContractAuditor` **PASS** (0 violações). O usuário
aprovou seguir para a Onda 2 ("sim").

## 2. Problema / Limitação Atual

A Onda 1 fechou os P0, mas o adapter ainda descartava campos que o harness envia
(`session_id`, `permission_mode`, `tool_use_id`, `agent_id/agent_type`, `source`,
`last_assistant_message`), não mapeava `PermissionRequest` nem `PostToolUseFailure`, e o
`PreToolUse` só sabia expressar `deny` (sem `ask` nem `additionalContext`). O guard nunca
via falhas de tool e o harness nunca recebia contexto extra da decisão.

## 3. Mudanças

1. **`harness_hook.py`**:
   - `_FORWARDED_FIELDS` repassa os campos comuns ao payload normalizado;
   - `PermissionRequest` -> `pre_tool_security_guard`: deny do guard vira
     `hookSpecificOutput.decision.behavior="deny"` com `message`; allow do guard **não**
     auto-aprova (prompt normal do usuário continua);
   - `PostToolUseFailure` entra em `_CONTEXT_EVENTS` (healer entrega contexto);
   - `PreToolUse`: `ask` explícito é repassado; `additionalContext` acompanha decisões;
     `allow` continua **nunca** repassado (não pular o prompt de permissão);
   - refactor C901: `_extract_edit_text`, `_format_pre_tool_use`, `_format_permission_request`.
2. **`.claude/settings.json`**: novo grupo `PermissionRequest` (matcher das tools, `onFailure: block`)
   e `PostToolUseFailure` (writes/notebooks). **`.codex/hooks.json`**: `PostToolUseFailure`.
3. **Governança**: `ADR-067 §5` atualizado, `state.md`, este documento.

## 4. TDD (RED → GREEN)

`tests/test_claude_hook_parity_wave2.py` (10 testes; RED com 8 falhas antes da implementação):
repasse dos campos comuns; `source`/`last_assistant_message`; `PermissionRequest` deny
(e não auto-approve no allow); contexto do `PostToolUseFailure`; `ask` repassado; `allow`
não repassado; `additionalContext` no denial; eventos declarados nos settings do Claude
e do Codex. Conjunto Onda 1 + Onda 2 + adapters: **41 passed**.

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| Smoke serial `-m "not slow"` | **657 passed** (647 da Onda 1 + 10 novos), 223 deselected, 130.36 s; 1 falha pré-existente (golden não-hermético ao artefato ONNX local, provada por A/B no PR #106 -- CI sem artefato passa) |
| `ruff check .` / `ruff format --check .` | **0 erros** (C901 refatorado) / 365 arquivos formatados |
| `mypy .` | **0 erros** (193 arquivos) |
| `audit --wiring` / `--structure` / `--contracts` | **PASS** / **PASS** / **PASS** |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: `harness_hook.py`, `.claude/settings.json`, `.codex/hooks.json`,
  testes e governança. Hooks de produção (`run_hook.py` e scripts) inalterados.
- **Rollback**: revert do PR restaura Onda 1.
- **Escopo honesto**: `SessionEnd`, `PreCompact/PostCompact`, `SubagentStart/Stop`,
  `TaskCreated/Completed` e `Notification` exigem hooks novos (scripts + wiring/reachability)
  e ficam para a Onda 3 com `mcp_tool`/`async`/`terminalSequence`.

## 7. Checklist

- [x] Fase 0 na ordem (contratos PASS) e aprovação para a Onda 2
- [x] TDD RED -> GREEN (10 testes novos; 41 no conjunto dos adapters)
- [x] ADR-067 §5, state.md e este documento
- [ ] Pre-Flight final (suíte ampla, Ruff, Mypy, Secrets, Wiring/Structure/Contracts)
