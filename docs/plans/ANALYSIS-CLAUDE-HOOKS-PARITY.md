# Análise: Engenharia Reversa dos Hooks do Claude Code vs Hooks do `corporate-engineer`

- **Tipo**: análise técnica + proposta (nenhum código alterado)
- **Fontes**: doc oficial `Hooks reference` (code.claude.com, capturada em 2026-12-14), `harness_hook.py`,
  `.claude/settings.json`, `.codex/hooks.json`, `.agents/hooks.json`, `run_hook.py`, plugin OpenCode V2,
  `tests/test_harness_adapters.py`
- **Status da proposta**: aguardando Gate 1 para implementação em ondas

---

## 1. O contrato do Claude Code (engenharia reversa)

### 1.1 Modelo mental

Um hook é disparado em um **evento do ciclo de vida**. Quando o evento dispara e o **matcher** casa,
o harness envia um **JSON de contexto por stdin** (command hooks) ou como corpo de POST (HTTP hooks)
para o **handler**. O handler pode agir e **opcionalmente retornar uma decisão** por código de saída,
stdout JSON e/ou stderr. Três níveis de configuração: evento → grupo de matcher → handlers.

### 1.2 Eventos (35)

Por cadência: sessão (`SessionStart`, `SessionEnd`, `Setup`), turno
(`UserPromptSubmit`, `UserPromptExpansion`, `Stop`, `StopFailure`, `Interrupt`), loop de tools
(`PreToolUse`, `PermissionRequest`, `PermissionDenied`, `PostToolUse`, `PostToolUseFailure`,
`PostToolBatch`, `SubagentStart`, `SubagentStop`, `TaskCreated`, `TaskCompleted`), contexto
(`PreCompact`, `PostCompact`, `InstructionsLoaded`), ambiente (`ConfigChange`, `CwdChanged`,
`DirectoryAdded`, `FileChanged`, `WorktreeCreate`, `WorktreeRemove`, `PreModelSwitch`,
`PostModelSwitch`), interação (`Notification`, `MessageDisplay`, `Elicitation`, `ElicitationResult`,
`TeammateIdle`, `PreSkillShellCommand`).

### 1.3 Tipos de handler

| Tipo | O que faz |
|---|---|
| `command` | Executa um comando; stdin = JSON do evento; saída por exit code + stdout/stderr |
| `http` | POST do JSON do evento em uma URL; resposta = mesmo formato JSON de saída |
| `mcp_tool` | Chama uma tool de um servidor MCP configurado (`server`, `tool`, `input` com `${path}`) |
| `prompt` | Envia um prompt a um modelo Claude (avaliação de turno único; retorna JSON) |
| `agent` | Gera um subagente com tools (Read/Grep/Glob) para verificar condições antes de decidir |

Campos comuns: `if` (regra de permissão, ex. `Bash(git *)`), `timeout` (s), `statusMessage`, `once`.
Command hooks: `command`, `args` (**exec form** quando presente; shell form sem ele), `async`,
`asyncRewake`, `shell` (`bash`/`powershell`), `onFailure` (`continue` | `block`).

### 1.4 Matchers

`"*"`/`""`/omitido = tudo; string de letras/dígitos/`_`/`-`/espaço/`,`/`|` = exato ou lista;
qualquer outro caractere = **regex JS não ancorada**. Em eventos de tool o matcher é comparado ao
`tool_name`; tools MCP aparecem como `mcp__<server>__<tool>` (plugin: `mcp__plugin_<plugin>_<server>__<tool>`).

### 1.5 Entrada comum

`session_id`, `prompt_id`, `transcript_path`, `cwd`, `scratchpad_dir`, `permission_mode`,
`effort`, `hook_event_name`; em subagentes também `agent_id`/`agent_type`. Específicos por evento:
`tool_name`/`tool_input`/`tool_use_id` (tools), `prompt` (UserPromptSubmit), `source` (SessionStart),
`stop_hook_active`/`last_assistant_message`/`background_tasks`/`session_crons` (Stop).

### 1.6 Contrato de saída

**Exit codes**:

| Saída | Exit 0 | Exit 2 | Outro |
|---|---|---|---|
| JSON válido | campos aplicam | bloqueia (mesmo com `allow`); campos lidos | campos decidem |
| JSON inválido | erro não-bloqueante | bloqueia (stderr = motivo) | erro não-bloqueante |
| Texto puro/vazio | sucesso | bloqueia (stderr) | erro não-bloqueante |

Exit 2 em `PreToolUse`/`UserPromptSubmit`/`Stop`/`SubagentStop`/`TaskCompleted`/`PreCompact`/etc. bloqueia
(o `Stop` **impede parar**: Claude continua); em eventos não-bloqueáveis (`PostToolUse`, `SessionStart`,
`Notification`…) só mostra stderr. Timeout em `PreToolUse` **não** bloqueia por padrão; `onFailure: "block"`
fecha esse buraco (`PostToolUse`, `Notification`, … não têm efeito).

**JSON universal**: `continue`, `stopReason`, `suppressOutput` (no-op), `systemMessage`,
`terminalSequence` (OSC allowlist). **Por evento**: `decision: "block"` + `reason` (Stop, UserPromptSubmit,
PostToolUse…); `hookSpecificOutput.hookEventName` + `permissionDecision` (`allow|deny|ask|defer`),
`permissionDecisionReason`, `updatedInput`, `additionalContext` (PreToolUse); `additionalContext`,
`initialUserMessage`, `watchPaths`, `sessionTitle`, `reloadSkills` (SessionStart); `decision.behavior`
(PermissionRequest).

### 1.7 Limites e comportamentos

- Timeouts default: 600 s (`command`/`http`/`mcp_tool`), 30 s (`prompt`, `UserPromptSubmit`,
  `PreModelSwitch`), 60 s (`agent`), 10 s (`MessageDisplay`), 1.5 s total (`SessionEnd`).
- Hooks do mesmo evento rodam **em paralelo**; teto de 12 hooks `prompt`/`agent` concorrentes.
- `Stop` tem teto de **8 continuações consecutivas**; `stop_hook_active=true` avisa que já está continuando.
- Strings de `additionalContext`/`systemMessage`/stdout limitadas a **10.000 chars**.
- Env exportado: `CLAUDE_PROJECT_DIR`, `CLAUDE_PLUGIN_ROOT`, `CLAUDE_PLUGIN_DATA`; `OTEL_*` removidos.
- Locais de config: `~/.claude/settings.json`, `.claude/settings.json`, `.claude/settings.local.json`,
  managed policy, plugin `hooks/hooks.json`, frontmatter de skill/subagente.
- Windows: shell form via Git Bash ou PowerShell; exec form exige um executável real (`.exe`).

---

## 2. O contrato do nosso projeto

```
harness (Claude/Codex/OpenCode/Antigravity)
  └─ harness_hook.py (adaptador de dialeto)  ─┐
     ou plugin OpenCode V2 (JS)              ─┤
                                             ▼
                          run_hook.py <nome> (whitelist ^[a-zA-Z0-9_]+$)
                                             ▼
      session_start | proactive_advisor | pre_tool_security_guard |
      post_tool_auto_healer | session_turnover_gate   (protojson injectSteps/decision)
```

- **`.agents/hooks.json`** (dialeto Antigravity): 5 eventos (`SessionStart`, `PreInvocation`,
  `PreToolUse`, `PostToolUse`, `Stop`), command hooks com cadeia de fallback de 5 interpretadores,
  `timeout: 15`.
- **`run_hook.py`**: resolve o workspace, encaminha para a `.venv` (timeout
  `CORP_HOOK_TIMEOUT_SECONDS`, default 60), fallback in-process, eventos `fallback_triggered` em stderr.
- **`harness_hook.py`**: traduz o dialeto Claude/Codex (`tool_name`/`tool_input`, `prompt`, `cwd`) para o
  contrato Corp (`toolCall.name/args`), mapeia `Write/Edit/MultiEdit/Bash…`, achata `edits`, extrai path de
  `apply_patch`, e converte a resposta para `hookSpecificOutput.{additionalContext,permissionDecision}`,
  `decision: block` (Stop) ou `systemMessage`. Fail-closed em `PreToolUse`.
- **`.claude/settings.json`**: 5 eventos; matchers `Write|Edit|MultiEdit|Bash` (Pre) e `Write|Edit|MultiEdit`
  (Post); `python` (PATH) em shell form; timeout 20.
- **`.codex/hooks.json`**: equivalente, matcher `Bash|apply_patch|Edit|Write`.
- **`.opencode/plugins/corp-pipeline/index.js`** (V2): espelha os mesmos 5 hooks, injeta no rascunho do
  prompt, entrega veredito do `Stop` no próximo turno, guard fail-closed.

---

## 3. Matriz de paridade (gaps)

Severidade: **P0** = bypass do guard ou hook que não executa (falso verde de segurança), **P1** = cobertura
ou contrato incompletos, **P2** = recursos avançados.

| # | Capacidade | Claude Code | corporate-engineer | Gap |
|---|---|---|---|---|
| 1 | Interpretador do hook | shell/exec configurável | shell form com `python` nu; **neste sandbox `python` não existe no PATH** → hook não inicia → `PreToolUse` segue (não-bloqueante por padrão) | **P0** |
| 2 | Falha/timeout do guard | `onFailure: "block"` ou exit 2 | fail-closed só se o processo rodar e imprimir JSON; timeout de 20 s mata e libera | **P0** |
| 3 | Cobertura de tools no matcher | tool events incluem `mcp__*`, `NotebookEdit`… | `Write|Edit|MultiEdit|Bash` (Claude) / `write_file|edit_file|run_command|bash` (Antigravity): tools MCP e NotebookEdit passam sem guard | **P0** |
| 4 | Ordem de timeouts | outer > inner | 20 s (harness) < 30 s (adapter) < 60 s (`run_hook`) — o de fora mata primeiro | **P0** |
| 5 | `Stop` em loop | `stop_hook_active` + teto de 8 continuações | adapter ignora `stop_hook_active`; gate pode re-bloquear até o teto | **P1** |
| 6 | Eventos cobertos | 35 | 5 (~14%) | **P1** |
| 7 | Decisões PreToolUse | `allow|deny|ask|defer` + `updatedInput` + `additionalContext` | só `deny` (ou silêncio) | **P1** |
| 8 | Campos de entrada repassados | todos (session, source, mode, agent, last message…) | descarta `session_id`, `source`, `permission_mode`, `tool_use_id`, `agent_id`, `last_assistant_message` | **P1** |
| 9 | Saída do Stop | `decision: block` **ou** `additionalContext` | usa `block` e `systemMessage`; nunca `additionalContext` | **P1** |
| 10 | Exit codes | 0/2/outro com semântica por evento | adapter sempre converte para exit 0 + JSON | **P1** (ok enquanto o JSON for válido) |
| 11 | `PostToolUseFailure` | evento próprio | não mapeado (o healer só roda em sucesso) | **P1** |
| 12 | `SessionEnd` / `PreCompact` / `PostCompact` | existem | não mapeados (sem limpeza/preservação de contexto) | **P1** |
| 13 | `SubagentStart/Stop`, `TaskCreated/Completed` | existem | não mapeados (swarm/mentor perdem observabilidade) | **P1** |
| 14 | `PermissionRequest` | decide `allow/deny` em nome do usuário | não mapeado | **P1** |
| 15 | Locais de config | 7 (settings global/local, managed, plugin, frontmatter…) | só `.claude/settings.json` + `.codex/hooks.json` + plugin OpenCode | **P2** |
| 16 | Tipos de handler | `command/http/mcp_tool/prompt/agent` | só `command` | **P2** |
| 17 | `async`/`asyncRewake` | suportados | síncronos (healer/turnover podem atrasar o turno) | **P2** |
| 18 | Hooks em paralelo | mesmo evento em paralelo | 1 handler por evento | **P2** |
| 19 | `terminalSequence`/`systemMessage` | notificações sem TTY | não usados | **P2** |
| 20 | Exec form + `${CLAUDE_PROJECT_DIR}` | recomendado para paths | caminho relativo em shell form | **P1** (junto do #1) |

---

## 4. Plano de paridade proposto

### Onda 1 — Segurança e confiabilidade (P0/P1 do mesmo pacote)

1. **Lançador de hook confiável**: shell form com `"${CLAUDE_PROJECT_DIR}"/.venv/Scripts/python.exe`
   (Windows) `||` `"${CLAUDE_PROJECT_DIR}"/.venv/bin/python` (Unix) `|| py || python3 || python`,
   espelhando a cadeia que o `.agents/hooks.json` já usa; ou exec form com args quando o binário existe.
2. **`onFailure: "block"`** em todos os `PreToolUse` command hooks (Claude), mantendo o JSON fail-closed.
3. **Matcher ampliado**: `Write|Edit|MultiEdit|NotebookEdit|Bash|mcp__.*` (Pre) e
   `Write|Edit|MultiEdit|NotebookEdit` (Post). No Codex, `Bash|apply_patch|Edit|Write` + tools MCP quando houver.
4. **Ordem de timeouts**: harness `60s` > adapter interno `45s` > `CORP_HOOK_TIMEOUT_SECONDS` `30s`.
5. **`stop_hook_active`**: quando `true`, o gate do Stop troca `decision: block` por
   `hookSpecificOutput.additionalContext` (feedback não-erro, sem loop).

### Onda 2 — Cobertura de eventos e contrato

6. Repassar campos de entrada relevantes (`session_id`, `source`, `permission_mode`, `tool_use_id`,
   `agent_id/agent_type`, `last_assistant_message`) ao payload normalizado.
7. Mapear `PostToolUseFailure` (healer), `SessionEnd` (telemetria/limpeza), `PreCompact`/`PostCompact`
   (preservar `state.md`), `SubagentStart/Stop` e `TaskCreated/TaskCompleted` (swarm/mentor),
   `Notification` e `PermissionRequest`.
8. `PreToolUse` com `additionalContext` e, quando fizer sentido, `updatedInput`/`ask`.
9. `Stop`: usar `additionalContext` para avisos e `block` só para reprovação real.

### Onda 3 — Recursos avançados

10. Handler `mcp_tool` chamando nosso próprio `CorporateEngineerMCPServer` (ex.: `quality_gate` no Stop,
    `secret_scan` no PostToolUse) em vez de subprocesso Python.
11. `async` para hooks pós-execução; `terminalSequence` para notificações; hooks empacotados em plugin
    (`hooks/hooks.json`) e frontmatter de skill/subagente.
12. Paridade de locais de config (`settings.local.json`, managed) e `http` para telemetria remota.

---

## 5. TDD e critérios de aceite (Onda 1)

- `tests/test_harness_adapters.py` estendido: (a) `.claude/settings.json` contém `onFailure: block` e
  matcher cobre `mcp__.*`/`NotebookEdit`; (b) timeout do harness > timeout interno do adapter
  > `CORP_HOOK_TIMEOUT_SECONDS`; (c) `stop_hook_active=true` nunca produz `decision: block`;
  (d) comando referencia `${CLAUDE_PROJECT_DIR}` e a cadeia de interpretadores; (e) `python` ausente do
  PATH ainda resolve o hook (cadeia) — comportamento coberto por teste de unidade do comando montado.
- Regressão: hooks ao vivo `5/5 rc=0`; plugin OpenCode e paridade `hooks.json`×plugin continuam
  travadas por `test_opencode_wiring.py`; `audit --wiring --strict` PASS.
- Pre-Flight completo (smoke, Ruff, Mypy, Secrets, Wiring, Structure, Contracts).

## 6. Riscos, Blast Radius e Rollback

- **Riscos**: um matcher mais amplo aumenta o custo do guard por tool MCP (poda por `if`/args mitiga);
  `onFailure: block` pode bloquear tools se o hook quebrar (é o comportamento desejado, mas exige
  timeout saudável); `stop_hook_active` mal tratado pode acabar com a proteção do Stop.
- **Blast radius**: `.claude/settings.json`, `.codex/hooks.json`, `harness_hook.py`, testes de adapters;
  nenhuma mudança em hooks de produção do pipeline (`run_hook.py` e scripts) na Onda 1.
- **Rollback**: revert do PR restaura os hooks anteriores; cada mudança é declarativa no settings.

## 7. Referências

- Claude Code, *Hooks reference* (code.claude.com/docs/en/hooks), capturado em 2026-12-14.
- `ADR-027` (run_hook resiliente), `ADR-047` (wiring vivo OpenCode), `ADR-050` (sysinit multi-harness),
  `IMP-0058` (hooks multi-harness reais), `ADR-055` (anti-auto-certificação).
- Arquivos citados na seção 2 deste documento.
