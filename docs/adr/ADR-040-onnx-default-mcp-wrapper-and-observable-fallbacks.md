# ADR-040: ONNX Runtime Padrão no Sistema 1, Launcher Cross-Platform MCP e Zero Fallbacks Silenciosos

- **Status**: Accepted / Implemented
- **Data**: 2026-11-29 (Implemented: 2026-12-01)
- **Ticket / Melhoria**: `IMP-0047`
- **Autores**: Corp-Pipeline Master Orchestrator

---

## 1. Contexto & Problema

Durante a verificação operacional do `corporate-engineer` no Windows, duas lacunas críticas foram identificadas:

1. **Bootstrap do Plugin MCP & Hooks dependente de `python` no `PATH` global**:
   - `.agents/plugins/corporate-engineer/mcp_config.json` define `"command": "python"` com `"args": ["launch_mcp.py", ...]`.
   - Em ambientes onde `python` não está no `PATH` global (ex.: sandbox Windows sem `python` global ou `py` sem instalação registrada), o processo pai falha antes mesmo de `launch_mcp.py` iniciar e redirecionar para `.venv\Scripts\python.exe`.
   - Em `.agents/hooks.json`, o comando tenta `py` → `python3` → `python` sem priorizar o Python isolado da `.venv` do workspace.

2. **Sistema 1 em heurística por padrão e fallbacks silenciosos**:
   - `SystemOneRouter.__init__()` e `cli/commands/system_one.py` (`decide --engine auto`) instanciam `HeuristicDecisionEngine()` por padrão em vez de `ONNXNLIDecisionEngine`.
   - `onnxruntime`, `tokenizers` e `numpy` não estão instalados na `.venv`.
   - Além disso, `models/` contém `model.onnx` (`Qwen2ForCausalLM` + `config.json`), mas não possui `models/tokenizer.json`, e `ONNXNLIDecisionEngine` aponta por padrão para `models/model_int8.onnx` sem auto-descoberta de `models/model.onnx`.
   - Mais crítico: quando `ONNXNLIDecisionEngine.decide_choice()`, `decide_noul()`, `decide_score()` ou `OutlinesDecisionEngine` caem em fallback heurístico (ou quando `launch_mcp.py` / `run_hook.py` / `proactive_advisor.py` degradam), o motivo do fallback é descartado ou não gera log estruturado visível ao usuário.

---

## 2. Requisitos Não-Funcionais & SLAs

- **Zero Fallbacks Silenciosos (Observabilidade)**: Todo fallback em qualquer camada (`system_one`, `anticipator`, `hooks_runner`, `mcp`, `run_hook`) DEVE emitir um evento JSON estruturado via `logging` (`stderr`, preservando `stdout` limpo para JSON/JSON-RPC/protojson) e propagar `fallback_reason` / `fallback_warnings` nas saídas de CLI, hooks e DTOs.
- **Prioridade `.venv` Cross-Platform**: `mcp_config.json` e `.agents/hooks.json` devem resolver `.venv\Scripts\python.exe` (Windows) e `.venv/bin/python` (POSIX) antes de recorrer a `py`, `python3` ou `python`, registrando fallback explícito quando não houver `.venv`.
- **Motor Padrão Neural-First com Degradação Segura**: `ONNXNLIDecisionEngine` passa a ser o motor padrão quando `engine=None` ou `--engine auto`, utilizando `onnxruntime` instalado na `.venv` e auto-descoberta de artefatos em `models/`.
- **Segurança & Imutabilidade**: Contratos DTO novos/estendidos herdam `_FrozenDTO` (`frozen=True`), e logs estruturados não devem vazar segredos nem poluir streams JSON em `stdout`.

---

## 3. Decisão Arquitetural

1. **Camada Central de Telemetria de Fallback (`src/corporate_engineer/telemetry/fallback.py`)**:
   - Criar `FallbackEvent` (`_FrozenDTO`) e `emit_fallback_event(...)` utilizando `logging.getLogger("corporate_engineer.fallback")` com handler dedicado em `sys.stderr` emitindo JSON estruturado (`event="fallback_triggered"`, `component`, `primary`, `fallback`, `reason`, `action_required`, `timestamp`).
   - Manter buffer consultável por contexto/processo ou helper de formatação para que CLI (`decide`, `benchmark`, `anticipate`, `run`), `ProactiveAnticipator` e `PreInvocation` hook exibam avisos explícitos (`[FALLBACK:...]`).
2. **`ONNXNLIDecisionEngine` Padrão & Auto-Descoberta (`system_one/nli_engine.py`, `router.py`, `cli/commands/system_one.py`)**:
   - Instalar `onnxruntime` (e dependências de tokenização/tensor: `tokenizers`, `numpy`) na `.venv` e declarar dependência opcional `[onnx]` / projeto em `pyproject.toml`.
   - Atualizar `ONNXNLIDecisionEngine` para auto-resolver `models/model_int8.onnx` → `models/model.onnx` → `models/qwen_int8_onnx/model.onnx` quando usado com `model_path` padrão, e emitir `emit_fallback_event()` em **todas** as transições para heurística (`_resolve_runtime`, `decide_choice`, `decide_noul`, `decide_score`, `evaluate`).
   - Atualizar `OutlinesDecisionEngine` para emitir `emit_fallback_event()` em todos os pontos de degradação.
   - Alterar `SystemOneRouter(engine=None)` e `decide --engine auto` para usar `ONNXNLIDecisionEngine(fallback_to_heuristic=True)` por padrão (com `ChoiceDecision`, `NoulDecision`, `ScoreDecision` carregando `engine_name` e `fallback_reason` opcionais para transparência total).
3. **Wrapper Cross-Platform MCP & Hooks Resilientes (`.agents/plugins/corporate-engineer/launch_mcp.mjs`, `mcp_config.json`, `.agents/hooks.json`)**:
   - Introduzir `launch_mcp.mjs` executado via `node` em `mcp_config.json`, que resolve deterministicamente `.venv/Scripts/python.exe` (Windows) ou `.venv/bin/python` (POSIX) antes de fazer fallback explícito (com log JSON estruturado em `stderr`) para `py` / `python3` / `python`, repassando para `launch_mcp.py`.
   - Atualizar `.agents/hooks.json` para tentar `..\.venv\Scripts\python.exe` e `../.venv/bin/python` antes de `py` / `python3` / `python`.

---

## 4. Alternativas Consideradas & Trade-Offs

| Alternativa | Prós | Contras | Decisão |
|---|---|---|---|
| Apontar `mcp_config.json` direto para `../../../.venv/Scripts/python.exe` | Zero wrapper extra | Quebra em Linux/macOS (`.venv/bin/python`) | Rejeitada |
| Wrapper `launch_mcp.mjs` via `node` + `launch_mcp.py` | Cross-platform (Windows + Linux/CI), prioriza `.venv` antes de `py`/`python` e loga fallback em `stderr` | Requer `node` no ambiente (presente no runtime Antigravity e `ubuntu-latest`) | **Escolhida** |
| Manter `HeuristicDecisionEngine` como padrão silencioso | Zero dependências ML | Ignora `onnxruntime` e mascara ausência de modelo/tokenizer | Rejeitada |

---

## 5. Consequências & Riscos

- **Positivas**:
  - Plugin MCP inicia mesmo sem `python` no `PATH` global no Windows.
  - Nenhum fallback passa despercebido: usuário e agente recebem log estruturado em `stderr` + aviso visível em CLI/hooks/DTOs.
  - Se `models/tokenizer.json` ainda não estiver presente no disco, o sistema informará explicitamente via log estruturado exatamente qual artefato falta (`tokenizer.json`), em vez de fingir operação neural ou silenciar a heurística.
- **Mitigações**:
  - Todos os logs estruturados são gravados exclusivamente em `sys.stderr` (nunca em `sys.stdout`) para não corromper protocolos JSON-RPC (MCP), protojson (hooks) ou `--format json`.
  - Testes existentes que esperam `HeuristicDecisionEngine` explícito continuam intactos; testes de contrato de `SystemOneRouter()` padrão serão atualizados via Shift-Left TDD.
