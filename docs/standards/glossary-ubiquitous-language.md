# Gloss?rio de Linguagem Ub?qua (DDD-lite)

> **Status**: can?nico (IMP-0129, 2026-12-27). Escopo: nomes can?nicos para dom?nios/modelos/fronteiras. Sem refactor em massa.

## Dom?nios (models/) ? fonte: `src/corporate_engineer/models/`

| Termo can?nico | M?dulo/DTO | Significado |
|---|---|---|
| `Base` | `models/base.py` (`_FrozenDTO`) | Base imut?vel Pydantic v2 para DTOs |
| `Orchestration` | `models/orchestration.py` | Estado/fluxo do pipeline e grafo |
| `Adversarial` | `models/adversarial.py` | Dial?tica, chaos matrix, vereditos |
| `Quality` | `models/quality.py` | Relat?rios de contrato/gates/qualidade |
| `SystemOne` | `models/system_one.py` | Roteamento NLI/heur?stico/decis?o r?pida |
| `MCP` | `models/mcp.py` | DTOs do hub/cliente MCP |
| `Eval` | `models/eval.py` | Avalia??o/scorecard/m?tricas |
| `LoRA` | `models/lora.py` | Pipeline de treino/adapta??o LoRA |
| `Telemetry` | `models/telemetry.py` | Tracing/observabilidade |
| `RAG` | `models/rag.py` | Indexa??o AST/busca de c?digo |

## Fronteiras

| Termo can?nico | Superf?cie | Notas |
|---|---|---|
| `Corp-Pipeline` | `.agents/` + `orchestrator/` | Pipeline 0?6 (n?o "workflow gen?rico") |
| `MCP Tool` | `mcp/server.py` (registry) | Nome est?vel snake_case; contrato no manifesto |
| `Hook` | `.agents/hooks.json` | Evento + handler run_hook.py |
| `CLI subcommand` | `cli/` | Comando p?blico; wiring obrigat?rio |
| `ADR` | `docs/adr/` | Decis?o arquitetural (n?o requisito) |
| `Spec SDD` | `docs/specs/IMP-XXXX/` | Requisitos/design/tasks (REQ/THR IDs) |

## Aliases proibidos (lista curada ? checker WARN)

| Evitar | Usar | Motivo |
|---|---|---|
| `PipelineDTO` | `Orchestration` DTO espec?fico | termo gen?rico; esconde dom?nio |
| `McpServerTool` | `MCPServerToolSpec` | nome real do DTO |
| `QualityReport` | nome espec?fico (`ContractAuditReport`, etc.) | amb?guo entre relat?rios |

> Lista pequena por design (zero falso positivo no baseline). Expandir s? com evid?ncia.
