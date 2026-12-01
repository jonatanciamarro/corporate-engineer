# PR-CORP-048 -- feat(system_one,telemetry,mcp,hooks): IMP-0047 -- ONNX Default, Cross-Platform MCP Wrapper & Zero Silent Fallbacks (ADR-040)

> **Branch**: `feat/IMP-0047-onnx-default-mcp-wrapper-fallback-logs`
> **Base**: `main` (`63868d6`)
> **ADR**: `docs/adr/ADR-040-onnx-default-mcp-wrapper-and-observable-fallbacks.md`
> **Data**: `2026-12-01`
> **Pre-Flight**: `APPROVED (471/471 PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0047` |
| Categoria | `RELIABILITY` / `ARCHITECTURE` / `OBSERVABILITY` |
| Título | ONNX Runtime Padrão no Sistema 1, Launcher Cross-Platform MCP (`launch_mcp.mjs`) & Zero Fallbacks Silenciosos |
| ADR | `ADR-040` |
| Branch | `feat/IMP-0047-onnx-default-mcp-wrapper-fallback-logs` |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Pytest | PASS | `471 passed in 93.28s` pós-merge `origin/main` (`63868d6`) via `.venv\Scripts\pytest -q` -- `EXIT=0` |
| Ruff check | PASS | `All checks passed!` -- `EXIT=0` |
| Ruff format | PASS | `205 files already formatted` -- `EXIT=0` |
| Mypy | PASS | `0 issues` (`114 source files`) -- `EXIT=0` |
| Secret Scanner | PASS | `0 secrets` -- `EXIT=0` |
| CLI Wiring Audit | PASS | `51/51` módulos conectados (`0` órfãos) -- `EXIT=0` |

## 3. Resumo das Mudanças

- **Telemetria Central de Fallback (`src/corporate_engineer/telemetry/fallback.py`, `models.py`)**: novo DTO congelado `FallbackEvent` (`_FrozenDTO`), `emit_fallback_event()` gravando JSON estruturado exclusivamente em `sys.stderr` (preservando `stdout` limpo para JSON/JSON-RPC/protojson), `capture_fallback_events()` via `ContextVar`, exportação em `telemetry/__init__.py` e `__init__.py`, e mapeamento `"telemetry"` em `ContextAwarePromptRefiner.DOMAIN_KEYWORDS`.
- **Sistema 1 Neural-First & Zero Fallbacks Silenciosos (`system_one/{nli_engine,outlines_engine,router}.py`, `cli/commands/system_one.py`, `pyproject.toml`)**: extra opcional `[onnx]` em `pyproject.toml`; `ONNXNLIDecisionEngine` padrão em `SystemOneRouter()` e `decide --engine auto` com auto-descoberta de `models/model_int8.onnx` -> `models/model.onnx` -> `models/qwen_int8_onnx/model.onnx`, captura explícita do erro de importação DLL/runtime e propagação de `engine_name` / `fallback_reason` em `ChoiceDecision`, `NoulDecision` e `ScoreDecision`.
- **ProactiveAnticipator & Hooks (`anticipator.py`, `hooks_runner.py`, `cli/commands/orchestrator.py`)**: coleta isolada de `FallbackEvent`s em `AnticipationPlan.fallback_warnings`, exibição em markdown/texto e tag compacta `[FALLBACK:N]` dentro do limite `<= 300` chars em `PreInvocation`.
- **Wrapper Cross-Platform MCP & Hooks (`.agents/plugins/corporate-engineer/{launch_mcp.mjs,launch_mcp.py,mcp_config.json}`, `.agents/hooks.json`, `run_hook.py`, `proactive_advisor.py`)**: bootstrap via `node launch_mcp.mjs` priorizando `.venv` (Windows/POSIX) com log JSON estruturado em `stderr` em caso de fallback, além de prioridade `.venv` em `.agents/hooks.json`.

## 4. Evidência Shift-Left TDD

- **RED**: `tests/test_fallback_telemetry_and_onnx_default.py` (`8 failed` antes da implementação).
- **GREEN**: Suíte completa pós-merge `origin/main` + `51/51` módulos wired no `CapabilityWiringAuditor`.
