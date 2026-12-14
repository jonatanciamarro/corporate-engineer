# PR-CORP-085 -- feat(hooks): IMP-0082 -- Onda 1 da Paridade com os Hooks do Claude Code (P0)

> **Branch**: `feat/IMP-0082-claude-hooks-parity-onda1`
> **Base**: `main` (`3f24442`, merge do [PR #109](https://github.com/jonatanciamarro/corporate-engineer/pull/109))
> **Ref**: `ADR-067`, `IMP-0082`, [ANALYSIS-CLAUDE-HOOKS-PARITY](docs/plans/ANALYSIS-CLAUDE-HOOKS-PARITY.md)
> **Status**: `IMPLEMENTED` (aguardando merge)
> **Data**: `2026-12-14`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0082` |
| Categoria | `AUTOMATION` / `SECURITY` |
| Título | Engenharia reversa dos hooks do Claude Code e paridade nos hooks do projeto (Onda 1) |
| ADR | `ADR-067` |
| Branch | `feat/IMP-0082-claude-hooks-parity-onda1` |
| Risco | `MEDIUM` (muda o dialeto de hooks do harness: fail-closed mais rígido e matcher mais amplo) |

O usuário pediu a reversão dos hooks do Claude Code para "fazermos igual". A Fase 0 rodou
antes da implementação (refiner -> contexto -> `o-que-voce-faria` D3/CONFIRM -> mentor,
`PhaseContractAuditor` PASS) e o Gate 1 foi aprovado pelo usuário.

## 2. Problema / Limitação Atual

A análise ([ANALYSIS-CLAUDE-HOOKS-PARITY](docs/plans/ANALYSIS-CLAUDE-HOOKS-PARITY.md)) classificou
20 gaps. Os **P0** (bypass real do guard):

1. Os lançadores `.claude/settings.json`/`.codex/hooks.json` usavam `python` nu; neste sandbox
   `python` não existe no PATH do processo -> o hook não inicia e o Claude Code trata falha de
   `PreToolUse` como **não-bloqueante** (a tool segue).
2. Sem `onFailure: "block"`, timeout (20 s) ou crash do guard liberava a tool.
3. O matcher não cobria `NotebookEdit` nem tools MCP (`mcp__*`) -- escritas por MCP passavam sem guard.
4. Timeouts invertidos: harness 20 s < adapter 30 s (hardcoded) < `run_hook.py` 60 s -- o de fora mata antes.

P1 resolvidos junto (mesmo pacote): `stop_hook_active` descartado pelo adapter (o gate sabe
respeitar, mas nunca recebia o dado) e Stop usando `systemMessage` em vez de
`hookSpecificOutput.additionalContext` para feedback não-bloqueante.

## 3. Mudanças

1. **`.claude/settings.json` / `.codex/hooks.json`**: comandos com
   `"${CLAUDE_PROJECT_DIR}"` (Claude) e cadeia
   `.venv/Scripts/python.exe || .venv/bin/python || py || python3 || python`; `onFailure: "block"`
   nos `PreToolUse`; matcher `Write|Edit|MultiEdit|NotebookEdit|Bash|mcp__.*` (Pre) e
   `Write|Edit|MultiEdit|NotebookEdit` (Post); `timeout: 60`.
2. **`harness_hook.py`**: `HARNESS_HOOK_TIMEOUT_SECONDS = 45.0` e `CHILD_HOOK_TIMEOUT_SECONDS = 30.0`
   com `_child_env()` injetando `CORP_HOOK_TIMEOUT_SECONDS`; `stop_hook_active` repassado no payload
   normalizado; Stop devolve `hookSpecificOutput.additionalContext` no caminho não-bloqueante;
   `NotebookEdit` no mapa de tools com `notebook_path`/`new_source`.
3. **Governança**: `ADR-067`, `IMP-0082` no backlog (`IMPLEMENTED`), `state.md`, este documento;
   a análise em `docs/plans/ANALYSIS-CLAUDE-HOOKS-PARITY.md`.

## 4. TDD (RED → GREEN)

`tests/test_claude_hook_parity.py` (9 testes; RED confirmado: 9 falhas de comportamento antes
da implementação):

- `PreToolUse` com `onFailure: block`; matcher cobre `NotebookEdit`/`mcp__`;
- comandos fixam `${CLAUDE_PROJECT_DIR}` e a cadeia da `.venv`;
- ordering `60 > 45 > 30` e `CORP_HOOK_TIMEOUT_SECONDS=30` no filho;
- `stop_hook_active` normalizado e repassado ao gate; Stop não-bloqueante com `additionalContext`;
- `NotebookEdit` normalizado; `.codex/hooks.json` usa a cadeia da `.venv`.

`tests/test_harness_adapters.py` (22 pré-existentes) segue verde: **31 passed**.

**Prova real do comando** do settings via `bash -c` com `${CLAUDE_PROJECT_DIR}`=cwd:
`rc=0` e `hookSpecificOutput.additionalContext` do `SessionStart` (o mesmo caminho em que
`python` nu falharia se ausente do PATH do harness).

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| Smoke serial `-m "not slow"` | **647 passed** (638 do `IMP-0080` + 9 novos), 223 deselected, 158.24 s; 1 falha pré-existente (golden não-hermético ao artefato ONNX local, provada por A/B no PR #106 -- CI sem artefato passa) |
| `ruff check .` / `ruff format --check .` | **0 erros** / 363 arquivos formatados |
| `mypy .` | **0 erros** (192 arquivos) |
| `audit --wiring` / `--structure` / `--contracts` | **PASS** / **PASS** / **PASS** |
| Prova do comando do settings | `bash -c` com `${CLAUDE_PROJECT_DIR}`=cwd: `rc=0` + `hookSpecificOutput.additionalContext` do `SessionStart` |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: `.claude/settings.json`, `.codex/hooks.json`, `harness_hook.py`, testes e
  governança. `run_hook.py`/hooks de produção inalterados.
- **Rollback**: revert do PR restaura a configuração anterior.

## 7. Checklist

- [x] Fase 0 na ordem (contratos PASS) e Gate 1 aprovado
- [x] Análise de engenharia reversa documentada (35 eventos, 5 handlers, matriz de 20 gaps)
- [x] TDD RED -> GREEN (9 testes novos; 31 no conjunto dos adapters)
- [x] Prova do comando do settings via bash real
- [x] Pre-Flight final (smoke serial 647 passed + 1 falha pré-existente; Ruff 0; Mypy 0 [192]; Wiring/Structure/Contracts PASS)
- [ ] Ondas 2 e 3 (`ADR-067 §5`) quando aprovadas
