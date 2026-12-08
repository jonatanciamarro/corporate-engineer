# PR-CORP-058 -- feat(harness): Hooks vivos em OpenCode / Claude Code / Codex + preview automático read-only do pipeline

> **Branch**: `feat/harness-live-wiring-and-auto-preview`
> **Base**: `main` (`origin/main` @ `8faa782`)
> **ADR**: sem ADR novo (estende `ADR-027` lifecycle hooks e `ADR-047` wiring vivo no OpenCode)
> **Data**: `2026-12-08`
> **Pre-Flight**: `APPROVED (audit --wiring --strict --test-marker "not slow" PASS | smoke 397/397 | Ruff 0 [259] | Mypy 0 [142] | Secrets 0)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0058` (parcial) + `HARNESS-LIVE-WIRING` |
| Categoria | `ORCHESTRATION` / `AUTOMATION` / `CAPABILITY` |
| Título | Hooks vivos multi-harness e preview automático do pipeline |
| Branch | `feat/harness-live-wiring-and-auto-preview` |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Smoke suite (`pytest -q -m "not slow"`) | PASS | `397 passed, 211 deselected in 75.95s` (com `node` no PATH) |
| Suíte completa (tier `slow`) | NÃO REEXECUTADA | `211` testes `slow` não rodados nesta sessão; os testes novos de refiner/preview rodaram isoladamente (3 PASS) |
| Ruff check / format | PASS | `All checks passed!` / `259 files already formatted` |
| Mypy | PASS | `0 issues` (`142` arquivos) |
| Secret Scanner | PASS | `0 secrets` |
| Wiring / Strict Test Verification | PASS | `audit --wiring --strict --test-marker "not slow"` |

## 3. Resumo das Mudanças

1. **Plugin OpenCode (`.opencode/plugins/corp-pipeline/index.js`)**:
   - `toHookPayload()` traduz o evento V2 (`tool`, `input`) para o contrato dos hooks Python (`toolCall.name/args` com `Path`/`Content`/`Replacement`/`CommandLine`), incluindo `write -> write_file`, `edit/multiedit/patch -> edit_file`.
   - `extractInjectedMessages()` lê `injectSteps[].systemMessage.systemMessage`.
   - O hook `prompt` injeta o retorno em `event.prompt.text` (bootstrap do `session_start` só no 1º prompt; `proactive_advisor` a cada prompt, agora recebendo `lastUserInput`).
   - O guard bloqueia também em `decision: deny`.
2. **Adaptador universal (`.agents/orchestration/hooks/harness_hook.py`)**:
   - Traduz o dialeto comum de Claude Code / Codex (`hook_event_name`, `tool_name`, `tool_input`, `prompt`, `cwd`) para o contrato Corp-Pipeline e converte a saída para `hookSpecificOutput.additionalContext` / `permissionDecision` / `systemMessage`.
   - Mapeia `Write/Edit/MultiEdit/apply_patch/Bash` e extrai o path de patches Codex (`*** Update File:`).
   - Stdlib-only; delega ao `run_hook.py` (que redireciona para a `.venv`).
3. **Configs de harness**:
   - `.claude/settings.json`: 5 hooks (SessionStart, UserPromptSubmit, PreToolUse, PostToolUse, Stop).
   - `.codex/hooks.json`: os mesmos 5 hooks (project layer).
   - `.mcp.json` (Claude Code) e `.codex/config.toml` (Codex): servidor MCP `corporate-engineer` via `launch_mcp.py`.
4. **PreInvocation enriquecido (`orchestrator/hooks_runner.py`)**:
   - `REF:<dominio>[<n>mod]` do `ContextAwarePromptRefiner` (bypass preservado; falha não quebra o hook).
   - `PIPE:0->1.7->G1 <RT_STATUS>/<G1_ACTION>`: preview **read-only** das fases `PLANNING -> RED_TEAM -> TRANSCENDENCE -> REVERIFY` + parecer do Gate 1 (`FrontierStaffAdvisorEngine`), em memória, sem checkpoints nem mutação. Custo medido: `0.01s`.
   - Saída sempre `<= 300` chars e ASCII-safe (o `→` quebrava o hook no console cp1252).
5. **Comando `/pipeline`**:
   - Fonte única `.agents/workflows/pipeline.md` (executa o `AutonomousEngineeringGraph` via `corporate-engineer run`, com `--interactive-gates`, `--dry-run`, `--strict-audit`).
   - Adaptadores `.opencode/commands/pipeline.md` e `.claude/commands/pipeline.md`; no Codex a skill existente `$corp-pipeline` aponta para o workflow.
6. **Registros e estado**: `.agents/orchestration/workflow-registry.md` (17 -> 18 workflows) e `state.md`.

## 4. Evidências

Exemplo de injeção automática (prompt MEDIUM):

```text
[CORP-PIPELINE / PROACTIVE INTELLIGENCE] MCP(MEDIUM)[security-reviewer,architect]
RT:VERIFIED(v=0,c=1) MENTOR:FULL(tips=2,q=1) ADV:D3/CONFIRM REF:mcp[3mod]
PIPE:0->1.7->G1 VERIFIED/CONFIRM: Definir modelos DTO Pydantic v2 ...
```

- Guard de segredo: `Write` com chave AWS -> `permissionDecision: deny` (`AKIA************MPLE`); `Write` limpo -> sem bloqueio.
- TDD: `tests/test_harness_adapters.py` (12), `tests/test_opencode_wiring.py` (+1), `tests/test_runtime_honesty_and_wiring.py` (+3 refiner/preview).

## 5. Riscos & Rollback

- **Risco**: hooks de prompt adicionam latência. Mitigado: preview medido em `0.01s`, teto de 300 chars, timeout de 15s no plugin e falhas absorvidas (CHAOS-001).
- **Risco**: hooks de projeto do Codex só rodam após confiança via `/hooks`.
- **Rollback**: `git revert 326411e` (ou do commit desta PR).
