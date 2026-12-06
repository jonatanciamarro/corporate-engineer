# ADR-047: Wiring Vivo no Harness OpenCode — Servidor MCP Configurado & Plugin Server-Part de Ciclo de Vida

- **Status**: Accepted / Implemented (merged `PR #57` / `dee7d02`)
- **Data**: 2026-12-06
- **Ticket / Melhoria**: Correção de defeito reportado pelo usuário ("todos os módulos devem funcionar automaticamente e não é isso que eu estou vendo acontecer")
- **Autores**: Corp-Pipeline Master Orchestrator
- **Branch**: `main` (`4919a3f`, working tree limpo antes da onda)

---

## 1. Contexto & Problema

### 1.1. Wiring auto-referente (defeito estrutural)
A Invariante 9 (ADR-044) declara módulos como `LIVE_HOOK` tomando `.agents/hooks.json` como raiz de reachability. Porém **nenhum harness externo consumia esse registro** na prática: o repositório não tinha `opencode.json`, `.opencode/` ou `.claude/`. O `.agents/plugins/corporate-engineer/mcp_config.json` usa formato genérico (`mcpServers`) que o harness em uso (OpenCode) não lê. Resultado: todos os portões passavam (552/552 testes, Ruff 0, Mypy 0, secrets 0, `audit --wiring --strict` PASS, doctor HEALTHY) e, ainda assim, **nada disparava no loop real do agente** — exatamente a reclamação do usuário. O `RuntimeReachabilityAudit` era, na raiz, auto-referente: `hooks.json` é válido só se alguém o executa.

### 1.2. Evidência da lacuna
- `grep hooks.json src/` → consumido apenas por `quality/wiring_auditor.py` e `quality/doctor.py` (auditoria).
- `glob opencode.json|.opencode/**|.claude/**` → zero resultados.
- Hooks individuais íntegros: os 5 despacham com `rc=0` quando invocados manualmente (via `run_hook.py`), provando que o defeito era o **consumidor**, não os módulos.

---

## 2. Requisitos Não-Funcionais

- **Disparo vivo real**: hooks de ciclo de vida e tools MCP devem executar dentro do harness em uso (OpenCode), não apenas na auditoria.
- **Zero fragilidade**: falha de hook nunca quebra o loop do agente (contrato CHAOS-001); `run_hook.py` continua resolvendo a raiz do workspace e priorizando `.venv` por si só.
- **Paridade mecanizada**: hook adicionado a `hooks.json` sem espelhamento no harness deve falhar em teste (guarda anti-prateleira).
- **Portabilidade**: nenhum caminho absoluto em artefatos versionados; resolver via localização própria (wrapper MCP) e `ctx.location` (plugin).
- **TDD Shift-Left**: teste RED antes dos artefatos; 4/4 GREEN depois; Ruff/Mypy 0.

---

## 3. Decisão Arquitetural

### 3.1. Servidor MCP configurado no harness (`opencode.json`)
`mcp.servers["corporate-engineer"]` (schema V2, `type: local`) executando o wrapper cross-platform `node .agents/plugins/corporate-engineer/launch_mcp.mjs -m corporate_engineer.cli mcp serve --workspace ../../..` com `PYTHONIOENCODING=utf-8`. O wrapper resolve a raiz do repositório a partir do próprio arquivo, prioriza `.venv` e injeta `PATH`/`PYTHONPATH` nos filhos (ADR-036/ADR-040). Efeito: as 18 tools read-only + `fix_auto` ficam alcançáveis no loop (namespace `corporate-engineer` no Code Mode).

### 3.2. Plugin server-part V2 (`.opencode/plugins/corp-pipeline/index.js`)
Consumidor real dos 5 hooks de `.agents/hooks.json`, mapeado aos domínios V2 do OpenCode:

| hooks.json | Plugin V2 |
|---|---|
| `SessionStart` → `session_start` | `setup(ctx)` na carga do plugin |
| `PreInvocation` → `proactive_advisor` | `ctx.session.hook("prompt", ...)` (admissão, 1×/prompt) |
| `PreToolUse` (matcher `write_file\|edit_file`) → `pre_tool_security_guard` | `ctx.tool.hook("execute.before", ...)` com matcher `write|edit|patch|multiedit|write_file|edit_file`; bloqueio propaga erro |
| `PostToolUse` → `post_tool_auto_healer` | `ctx.tool.hook("execute.after", ...)` |
| `Stop` → `session_turnover_gate` | `ctx.event.subscribe({ types: ["session.idle"] })` com cleanup via `AbortController` |

Despacho via `spawnSync` (timeout 15s herdado de `hooks.json`), saída do hook emitida em `stderr` prefixada `[corp-pipeline:<hook>]` (preserva `stdout` limpo), exceções 100% absorvidas — exceto o bloqueio legítimo do security guard.

### 3.3. Guarda de paridade (`tests/test_opencode_wiring.py`)
Quatro testes Shift-Left: (1) `opencode.json` conecta o servidor MCP correto (comando, módulo, subcomando, não desabilitado); (2) plugin despacha os 5 hooks; (3) plugin registra os domínios V2 (`execute.before/after`, `prompt`, `session.idle`); (4) **paridade mecânica** — extração recursiva (incluindo entradas aninhadas `matcher`/`hooks`) dos nomes despachados por `hooks.json` deve coincidir com o conjunto esperado e estar presente no plugin. Qualquer hook novo sem espelhamento quebra o teste.

---

## 4. Consequências

- **Positivo**: os módulos do framework passam a disparar automaticamente no loop do agente (context injection, advisor por prompt, guarda de segurança em write/edit, auto-healer pós-edição, gate de turnover no idle); as tools MCP ficam nativamente alcançáveis; a paridade é travada por teste.
- **Riscos & mitigações**: evento `session.idle` desconhecido em versões futuras degrada para warning no log (absorvido); custo de subprocesso por hook é limitado por timeout de 15s e matchers estreitos; `hooks.json` permanece fonte de verdade declarativa.
- **Follow-up proposto (Invariante 6)**: estender `RuntimeReachabilityAudit` para aceitar o plugin OpenCode como raiz adicional (elimina a auto-referência restante da auditoria) — registrado como `IMP-0055` no backlog, aguardando aprovação.

---

## 4.1. Follow-up: resolução do ONNX no caminho dos hooks

Ao validar o disparo vivo, o `proactive_advisor` (executado de `.agents/orchestration/hooks`) reportou `[FALLBACK:1]`: `_resolve_default_model_path` resolvia `models/` contra o CWD e não achava o artefato da raiz, degradando para heurística. Uma primeira tentativa de busca por ancestrais no resolver global foi revertida por quebrar 4 testes legítimos que dependem do isolamento via `chdir(tmp_path)`. A correção adotada é no boundary: `_resolve_default_model_path(..., search_root=None)` preserva o comportamento histórico por omissão; `ONNXNLIDecisionEngine(workspace_root=...)` e `SystemOneRouter(workspace_root=...)` propagam a raiz; e `ProactiveAnticipator` passa `self.workspace_path`. Coberto por teste Shift-Left em `tests/test_system_one.py`.

---

## 5. Evidências & Portões (2026-12-06)

- **RED → GREEN**: `tests/test_opencode_wiring.py` 4 failed → **4 passed**; Ruff `check`/`format` limpos; Mypy `0`.
- **Disparo vivo MCP**: após salvar `opencode.json`, o harness reconectou automaticamente e o catálogo Code Mode passou a expor `corporate-engineer` (18 tools); chamada real `env_doctor` em-loop retornou `HEALTHY` (5/5 PASS).
- **Hooks íntegros**: 5/5 `rc=0` via `run_hook.py` (dispatch manual).
- **Sintaxe do plugin**: `node --check` exit 0.
- **Regressão**: suíte completa 552/552 PASS (5:35) antes da onda; novos testes aditivos.
