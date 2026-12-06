# PR-CORP-057 -- feat(orchestrator,cli,mcp,harnesses): IMP-0057 -- Comando Universal `/sysinit` & Wake-Up Real Multi-Harness (ADR-050)

> **Branch**: `feat/IMP-0057-universal-sysinit`
> **Base**: `main` (`31acccd`, pós-merge `PR #59`)
> **ADR**: `docs/adr/ADR-050-universal-sysinit-multi-harness-wakeup.md`
> **Data**: `2026-12-06`
> **Pre-Flight**: `APPROVED (test_sysinit.py 11/11 + audit --wiring --strict --test-marker "not slow" PASS pós-fix | Ruff 0 [256] | Mypy Win/Linux 0 [141 / 74] | Secrets 0 | Wiring 61/61 + Reachability 47/47 PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0057` |
| Categoria | `ORCHESTRATION` / `AUTOMATION` / `CAPABILITY` |
| Título | Comando Universal `/sysinit` & Wake-Up Real Multi-Harness |
| ADR | `ADR-050` |
| Branch | `feat/IMP-0057-universal-sysinit` |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Full suite (`pytest -q`) | PASS | `test_sysinit.py` `11 passed in 8.48s` + `audit --wiring --strict --test-marker "not slow"` `PASS` pós-fix Linux (`586 passed` na suíte completa pré-fix) |
| Ruff check / format | PASS | `All checks passed!` / `256 files already formatted` |
| Mypy | PASS | `0 issues` (`141` arquivos Windows & `74` `src/` `--platform linux`) |
| Secret Scanner | PASS | `0 secrets` |
| Wiring / Reachability | PASS | `wiring_audit` `61/61 PASS`; `runtime_reachability` `47` módulos (`25 LIVE_HOOK` + `14 LIVE_MCP` + `8 OFFLINE_TOOL`), zero órfãos/CLI-only |

## 3. Resumo das Mudanças

1. **Contratos & Motor (`models.py`, `orchestrator/sysinit.py`)**:
   - `_FrozenDTO`: `SysInitProbeStatus`, `SysInitCheckResult`, `SysInitReport`.
   - `UniversalSysInitEngine`: `threading.RLock()` + execução concorrente isolada por `contextvars.copy_context()` cobrindo 6 sondas reais:
     1. `state_and_git`: reconciliação direta entre `state.md` e `git rev-parse`/`git status` (sem fallback silencioso `"main"`).
     2. `environment_doctor`: diagnóstico real (`fix=True` na CLI pela política *Resolution-First*, `fix=False` no MCP).
     3. `onnx_nli_probe`: micro-inferência real via `ONNXNLIDecisionEngine` confinada ao workspace + captura de `FallbackEvent`.
     4. `mcp_stdio_handshake`: JSON-RPC 2.0 `initialize` + `tools/list` com timeout estrito, cleanup da árvore de processos (`CREATE_NEW_PROCESS_GROUP` + `taskkill /T /F` no Windows em `finally`) e comparação contra `expected_mcp_tools_count` para detectar cache stale do harness.
     5. `fast_quality_gate`: `secret_scan` + `wiring_audit` sem disparar `pytest`.
     6. `harness_adapters`: auditoria da presença dos adaptadores multi-harness.
2. **6 Elos de Auto-Conexão**:
   - Exportação `UniversalSysInitEngine` em `orchestrator/__init__.py` e `__init__.py`.
   - CLI modular `sysinit` (`cli/commands/sysinit.py`, `cli/commands/__init__.py`, `cli/parser.py`, `cli/main.py`) com `--fix/--no-fix`, `--no-cache`, `--skip-mcp-probe`, `--timeout`, `--strict`, `--format`, `--output`.
   - Tool MCP read-only `sysinit_probe` (`mutating=False`, `fix=False`, confinamento de path) em `mcp/server.py` (`21` tools no catálogo).
   - Domínio `"sysinit"` em `ContextAwarePromptRefiner.DOMAIN_KEYWORDS` (impedindo `should_bypass()` em prompts curtos `/sysinit`).
3. **Adaptadores Multi-Harness & Registros**:
   - Núcleo `.agents/workflows/sysinit.md` + adaptadores `.opencode/commands/sysinit.md`, `.claude/commands/sysinit.md`, `CLAUDE.md`, `AGENTS.md`, `GEMINI.md` e registros `.agents/orchestration/{workflow,capability,tool}-registry.md`.
