# PR-CORP-070 -- refactor(orchestrator): IMP-0070 onda 3 -- `run_pipeline` na meta ≤ 80 LOC (ADR-061)

> **Branch**: `feat/IMP-0070-run-pipeline-target`
> **Base**: `main` (`e5c77c5`, pós-merge `PR #83`)
> **ADR**: `docs/adr/ADR-061-god-file-decomposition-and-structural-budget.md`
> **Data**: `2026-12-12`
> **Pre-Flight**: `APPROVED (audit --strict PASS | 776 tests collected | Ruff 0 [309 files formatted] | Mypy 0 [161] | Secrets 0 | audit --wiring --strict PASS | reachability 53 modules 0 orphans)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0070` (onda 3) |
| Categoria | `MAINTAINABILITY` / `ARCHITECTURE` |
| Título | Otimização estrutural: `run_pipeline` ≤ 80 LOC (meta do ADR-061) |
| ADR | `ADR-061` |
| Branch | `feat/IMP-0070-run-pipeline-target` |
| Risco | `HIGH` (loop principal do orquestrador, reprompts dos Gates, checkpoints) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Suíte completa (`audit --strict`) | PASS | `776` testes coletados, execução completa PASS |
| Ruff check / format | PASS | `All checks passed!` / `309 files already formatted` |
| Mypy | PASS | `0 issues` em `161` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Wiring / Reachability | PASS | strict PASS; `53` módulos, `0` órfãos, `0` CLI-only |

## 3. Resumo das Mudanças

1. **Loop de orquestração**: `PipelinePhaseExecutor.run_pipeline_loop` conduz as fases
   `1→1.7`, TDD, IMPLEMENT/AUDIT e os Gates 1/2, controlando reprompts e retornos terminais;
   `advance_gate_reprompt` unifica o contador compartilhado dos dois Gates.
2. **Setup enxuto**: `_initial_run_warnings` extrai a montagem de warnings de simulação.
3. **Entrega separada**: `DeliveryPhaseExecutor` (`orchestrator/delivery_phases.py`) recebe a
   fase DELIVER -- feita quando o próprio orçamento estrutural acusou `graph_phases.py` em
   `892` LOC (> `800`), sem congelar violação nova no baseline.
4. **`run_pipeline` 175 → 67 LOC** (total **557 → 67**); ratchet do teste apertado para `67`.

## 4. TDD & Evidências

- Golden de caracterização idêntico (relatório dry-run, sequência de checkpoints, catálogo MCP).
- Ratchet RED (`175 > 80`) → GREEN (`67 ≤ 67`).
- Red Team (`dialectic`): `VERIFIED` com execução da Chaos Matrix (`--execute-chaos`).

## 5. Riscos & Rollback

- **Riscos**: reprompt compartilhado entre Gates e ordem de checkpoints -- mitigados pelo
  golden e pelos testes de regressão (67 testes do grafo).
- **Rollback**: `git revert` do PR; módulos `graph_phases`/`delivery_phases` são internos.

## 6. Checklist

- [x] Golden de caracterização preservado
- [x] TDD ratchet RED→GREEN
- [x] Pre-Flight completo (`audit --strict`)
- [x] `audit --wiring --strict` + reachability
- [x] `state.md` e backlog atualizados
