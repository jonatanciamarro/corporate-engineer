# ADR-067: Paridade com o Contrato de Hooks do Claude Code (`IMP-0082`)

- **Status**: Aceito (2026-12-14) -- Onda 1 implementada na branch `feat/IMP-0082-claude-hooks-parity-onda1`; Ondas 2 e 3 registradas como follow-up
- **Data**: 2026-12-14
- **Ticket / Melhoria**: `IMP-0082`
- **Autores**: Corp-Pipeline Master Orchestrator (Fase 0 executada: refiner -> contexto -> `o-que-voce-faria` D3/CONFIRM -> mentor, contratos PASS)

---

## 1. Contexto & Evidência

O pedido foi "engenharia reversa dos hooks do Claude Code para fazermos igual nos hooks
deste projeto". A reversão está em
[`docs/plans/ANALYSIS-CLAUDE-HOOKS-PARITY.md`](../plans/ANALYSIS-CLAUDE-HOOKS-PARITY.md),
baseada na doc oficial (capturada em 2026-12-14) e nos arquivos reais
(`.claude/settings.json`, `.codex/hooks.json`, `.agents/hooks.json`,
`harness_hook.py`, `run_hook.py`, plugin OpenCode V2).

Resumo do contrato do Claude Code: 35 eventos; handlers `command/http/mcp_tool/prompt/agent`;
JSON por stdin; decisões por exit code (0/2/outro) + JSON (`continue`, `systemMessage`,
`decision: block`, `hookSpecificOutput.{permissionDecision, updatedInput, additionalContext}`);
matchers exatos/lista/regex; `onFailure: "block"`; `stop_hook_active` e teto de 8 continuações;
timeouts por tipo de hook.

Gaps P0 encontrados no nosso lado: (1) lançadores dependiam de `python` nu no PATH
(inexistente neste sandbox -- o hook não inicia e o `PreToolUse` segue); (2) sem
`onFailure: "block"`, timeout/crash do guard liberava a tool; (3) matcher não cobria
`NotebookEdit` nem tools MCP; (4) timeouts invertidos (harness 20 s < adapter 30 s < filho 60 s).

## 2. Opções Consideradas

| Opção | Prós | Contras | Decisão |
|---|---|---|---|
| **A (Escolhida)**: paridade incremental em 3 ondas, começando pelos P0, mantendo o contrato Corp-Pipeline como fonte única | Preserva o núcleo (run_hook + hooks de produção já testados) e melhora só o dialeto do harness; cada onda validável | Mais iterações | **Aceita (Onda 1)** |
| B: migrar os hooks para o formato nativo do Claude Code (handlers prompt/agent/http, 35 eventos) | Paridade máxima rápida | Duplicaria a lógica em todos os harnesses; abandonaria o contrato multiprovider (OpenCode/Codex/Antigravity) | Rejeitada |
| C: manter como está e só documentar os gaps | Zero custo | Bypass real do guard (P0) permaneceria | Rejeitada |

## 3. Decisão (Onda 1)

1. **Lançador confiável**: comandos usam `"${CLAUDE_PROJECT_DIR}"` (Claude) e a cadeia
   `.venv/Scripts/python.exe || .venv/bin/python || py || python3 || python` (Claude e Codex).
2. **Fail-closed no harness**: `onFailure: "block"` em todos os handlers `PreToolUse`.
3. **Matcher ampliado**: `Write|Edit|MultiEdit|NotebookEdit|Bash|mcp__.*` (Pre) e
   `Write|Edit|MultiEdit|NotebookEdit` (Post); Codex equivalente.
4. **Ordenação de timeouts**: harness `60 s` > adapter `45 s` > filho `30 s`
   (`CORP_HOOK_TIMEOUT_SECONDS` injetado pelo adapter).
5. **Stop sem loop**: `stop_hook_active` repassado ao gate; feedback não-bloqueante em
   `hookSpecificOutput.additionalContext` em vez de `systemMessage`.
6. **`NotebookEdit`** normalizado (`notebook_path` -> `Path`, `new_source` -> `Content`/`Replacement`).

## 4. Consequências, Blast Radius & Rollback

- **Positivas**: o guard passa a rodar de fato e a fechar em falha; tools MCP e notebooks deixam
  de passar sem análise; o Stop não re-bloqueia; prova real do comando via bash (`rc=0`).
- **Negativas / Riscos**: matcher mais amplo aumenta o custo por chamada de tool MCP
  (mitigado por `if`/args e timeouts); `onFailure: block` pode bloquear se o hook quebrar --
  é o comportamento desejado, com timeout saudável.
- **Blast Radius**: `.claude/settings.json`, `.codex/hooks.json`, `harness_hook.py`,
  `tests/test_claude_hook_parity.py`, governança. Hooks de produção inalterados.
- **Rollback**: revert do PR restaura os arquivos declarativos anteriores.

## 5. Follow-ups

- **Onda 2 (ENTREGUE, branch `feat/IMP-0082-claude-hooks-parity-onda2`)**: campos de entrada
  repassados (session/source/permission_mode/tool_use_id/agent_id/agent_type/
  last_assistant_message); `PermissionRequest` (deny do guard vira decisão explícita; allow
  não auto-aprova) e `PostToolUseFailure` mapeados; `PreToolUse` com `ask` e `additionalContext`
  (allow continua não repassado). `SessionEnd`, `PreCompact`/`PostCompact`,
  `SubagentStart/Stop`, `TaskCreated/Completed` e `Notification` exigem hooks novos e ficam
  na Onda 3.
- **Onda 3 (ENTREGUE, branch `feat/IMP-0082-claude-hooks-parity-onda3`, Gate 1/2 auto-aprovados
  pelo usuário)**: `async: true` nos handlers `PostToolUse`/`PostToolUseFailure`; `Notification`
  com `terminalSequence` (BEL) emitido localmente pelo adapter, sem despacho de hook (nenhum
  script/módulo novo).
- **PostCompact (ENTREGUE, branch `feat/IMP-0082-post-compact-context`)**: o `PostCompact`
  reexecuta o hook `session_start` (contexto do `state.md` re-injetado no próximo prompt) no
  Claude Code e no plugin OpenCode, assinando o evento real `session.compaction.ended`.
  **Deliberadamente fora de escopo, com justificativa**: `SessionEnd` (o harness dá 1,5 s
  TOTAL para seus hooks -- nosso gate com secret scan/wiring estouraria sempre, então
  seria teatro); `SubagentStart/Stop` e `TaskCreated/Completed` (o OpenCode só expõe
  `experimental.job.updated`, sem análogo fiel -- exige uma decisão de desenho própria
  para não criar hook sem consumidor real); handler `http`, empacotamento em plugin e
  locais de config adicionais (infraestrutura do harness).
- **`mcp_tool` (ENTREGUE, branch `feat/IMP-0082-mcp-tool-handler`)**: MCP tool read-only
  `hook_quality_gate` devolve JSON de hook válido (`{}` quando o fast gate passa;
  `{"decision": "block", "reason": ...}` quando falha) e o `Stop` do Claude Code declara o
  handler `mcp_tool` (`server: corporate-engineer`, `tool: hook_quality_gate`,
  `onFailure: continue`) -- o próprio gate do projeto mantém o agente trabalhando ao parar.
  Catálogo MCP golden regenerado (+1 tool).
- **PreCompact (ENTREGUE, branch `feat/IMP-0082-precompact-context`)**: na compactação, o adapter
  devolve instruções em texto puro (stdout) para o resumo preservar a branch/onda do `state.md`;
  tratado localmente, sem despachar hook, e tolerante a `state.md` ausente.
  **Permanece como follow-up**: `SessionEnd`/`PostCompact`/
  `SubagentStart/Stop`/`TaskCreated/Completed` (exigem hooks novos + `hooks.json` + paridade do
  plugin OpenCode), handler `mcp_tool` (exige MCP tool que devolva JSON de hook válido), `http`,
  empacotamento em plugin e locais de config adicionais.
- **Onda 3**: handler `mcp_tool` chamando o próprio `CorporateEngineerMCPServer`; `async`;
  `terminalSequence`; plugin `hooks/hooks.json`; frontmatter de skill/subagente; paridade de
  locais de config e `http`.
- Limitação de teste restante: `stop_hook_active` do harness real só é observável em sessão
  interativa do Claude Code (coberto por unidade no adapter/gate).
- **Decisões de 2026-12-22 (`IMP-0102`)**: dos pendentes restantes, nenhum é implementado agora,
  com motivo registrado por item:
  - handler `http`: sem consumidor real (não há endpoint HTTP de hooks no projeto) --
    implementar seria um handler sem uso; reavaliar quando existir um serviço que receba
    eventos de hook.
  - empacotamento em plugin: `.claude/settings.json` + `.codex/hooks.json` + plugin OpenCode já
    entregam o disparo vivo; empacotar como plugin do Claude é distribuição, não capacidade nova.
  - locais de config adicionais: a paridade atual é travada por teste entre `hooks.json` e o
    plugin OpenCode; multiplicar locais criaria fontes de verdade sem consumidor
    (`.claude/settings.local.json` passa a ser git-ignored por segurança).
  - `SessionEnd`/`SubagentStart/Stop`/`TaskCreated/Completed` seguem fora de escopo com as
    justificativas acima (orçamento de 1,5 s do harness / sem análogo no OpenCode).

## 6. Referências

- Claude Code, *Hooks reference* (code.claude.com/docs/en/hooks), 2026-12-14.
- `ADR-027`, `ADR-047`, `ADR-050`, `ADR-055`; `IMP-0058`, `IMP-0025`.
- `docs/plans/ANALYSIS-CLAUDE-HOOKS-PARITY.md`, `docs/pull_requests/PR-CORP-085.md`.
