# PR-CORP-101 -- feat(sprint8): IMP-0109/0111 -- IA & MCP

> **Branch**: `feat/IMP-0109-sprint8-ai-mcp`
> **Base**: `main` (`49ebbf0`, merge do [PR #133](https://github.com/jonatanciamarro/corporate-engineer/pull/133))
> **Ref**: `IMP-0109`, `IMP-0111` (Sprint 8 -- última onda do 2º programa)
> **Status**: `IMPLEMENTED`
> **Data**: `2026-12-22`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| IDs | `IMP-0109` + `IMP-0111` |
| Categoria | `INTEGRATION` / `AI` |
| Sprint | 8 de 8 |
| Risco | `LOW-MEDIUM` (tools read-only novas; coleta opcional no eval) |

## 2. Problema / Limitação Atual

1. `eval-drift` (`IMP-0096`) e a calibração (`IMP-0095`) só eram alcançáveis pela CLI.
2. A calibração lia pares `(prob, label)` de JSONL manual -- nada no pipeline os gerava.

## 3. Mudanças

1. **`mcp/tool_specs.py` + `mcp/tool_handlers.py` + `mcp/server.py`** (`IMP-0109`): tools read-only
   `eval_drift` (ADR baseline vs último relatório, tolerância configurável) e `calibration_report`
   (Platt/isotônica sobre pares JSONL). Catálogo 25 → 27, golden regenerado.
2. **`eval/holdout.py` + `cli/commands/evaluation.py`** (`IMP-0111`): `ranking_sink` opcional em
   `_evaluate_engine`, `_record_engine` extraído (limite de 120 LOC do orçamento estrutural),
   `pairs_sink` em `run_default_evaluation` e `dump_calibration_pairs` gravando
   `{prefix}.{engine}.jsonl`; flag `--dump-pairs` no `eval-holdout`; exports em `eval/__init__.py`.

## 4. TDD (RED → GREEN)

`tests/test_sprint8_ai_mcp.py` (novo, 2 testes):
- `eval_drift`/`calibration_report` presentes no `TOOL_SPECS` e `mutating=False`;
- `dump_calibration_pairs` gera `pairs.onnx.jsonl` e o loader de calibração o consome (roundtrip).
- Golden `mcp_tool_catalog.json` regenerado (`CORP_UPDATE_GOLDEN=1`);
- Bateria MCP/eval/estrutural: **25 passed, 1 skipped** (holdout/sprint4/sprint8 + structural baseline).

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| `pytest` (MCP/eval/estrutural) | **25 passed, 1 skipped** |
| `mypy` (5 arquivos fonte) | **0 erros** |
| `ruff check` | **0 erros** |
| Pre-push strict audit | executado no push desta branch |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: catálogo de tools MCP (golden), pipeline de eval, CLI.
- **Rollback**: revert do PR.
- **Riscos**: tools read-only não mutam o workspace; o `--dump-pairs` é opt-in e escreve só o
  prefixo indicado (path confinado no MCP).

## 7. Checklist

- [x] Itens aprovados pelo usuário
- [x] TDD RED -> GREEN (2 testes)
- [x] backlog + state.md + este documento
- [ ] Pre-Flight final (pre-push no push da branch)
