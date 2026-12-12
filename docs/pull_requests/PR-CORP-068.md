# PR-CORP-068 -- refactor(orchestrator): IMP-0070 -- Decomposição do `run_pipeline` em step executors (ADR-061)

> **Branch**: `feat/IMP-0070-graph-phase-executors`
> **Base**: `main` (`3759883`, pós-merge `PR #79`)
> **ADR**: `docs/adr/ADR-061-god-file-decomposition-and-structural-budget.md`
> **Data**: `2026-12-11`
> **Pre-Flight**: `APPROVED (full 776 passed | Ruff 0 [306 files formatted] | Mypy 0 [160] | Secrets 0 | audit --wiring --strict PASS | audit --structure PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0070` |
| Categoria | `MAINTAINABILITY` / `ARCHITECTURE` |
| Título | Decomposição do `orchestrator/graph.py` (fases de `run_pipeline` em step executors) |
| ADR | `ADR-061` |
| Branch | `feat/IMP-0070-graph-phase-executors` |
| Risco | `HIGH` (loop principal do orquestrador, checkpoints e Gates) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Suíte completa (`pytest`) | PASS | `776 passed in 490.14s` |
| Ruff check / format | PASS | `All checks passed!` / `306 files already formatted` |
| Mypy | PASS | `0 issues` em `160` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Wiring / Reachability | PASS | `audit --wiring --strict` PASS |
| Structural Budget | PASS | `audit --structure` PASS (baseline podado) |

## 3. Resumo das Mudanças

1. **Caracterização antes do move (`tests/golden/`, `tests/test_graph_decomposition.py`)**:
   golden do `RunExecutionReport` dry-run, sequência de fases dos checkpoints, contrato do catálogo
   MCP (`24` tools) e ratchet estrutural de `run_pipeline`.
2. **`orchestrator/graph_phases.py` (novo)**: `PipelinePhaseExecutor` com `run_tdd_phase`,
   `run_gate_1_phase`, `run_gate_2_phase` e `run_delivery_phase` (+ helpers privados de entrega),
   e `GatePhaseOutcome` para o fluxo terminal/reprompt dos Gates.
3. **`orchestrator/graph.py`**: `run_pipeline` delegando às fases executadas fora da classe -
   **557 → 357 LOC** (teto do ratchet: `380`), sem mudança de comportamento (golden idêntico
   antes/depois).
4. **6 elos**: export em `orchestrator/__init__.py`, referência de teste AST, alcance por
   MCP/hooks via `graph.py` e baseline estrutural podado (2 entradas encolhidas).
5. **Escopo honesto**: as fases de planejamento/dialética e o loop implement-audit seguem em
   `run_pipeline`; a meta final `≤ 80 LOC` do ADR-061 permanece como follow-up das próximas ondas.

## 4. TDD & Evidências

- Ordem RED→GREEN real: characterization suite escrita e congelada **antes** da extração
  (golden passava no código original), ratchet em RED (`557 > 380`) e GREEN após a extração
  (`357`).
- `4` testes novos em `tests/test_graph_decomposition.py`; regressão dos testes do grafo
  (`63 passed`).
- Red Team (`dialectic`): `VERIFIED`, `0` vulnerabilidades; matriz de caos `CHAOS-001`
  (cancellation/cleanup) mantida no tier de resiliência.

## 5. Riscos & Rollback

- **Riscos**: alterar silenciosamente a ordem de checkpoints/rollback é o pior modo de falha -
  mitigado pelo golden de sequência de fases e pelo snapshot do relatório.
- **Rollback**: `git revert` do PR restaura o corpo original em `run_pipeline`;
  `graph_phases.py` é interno e não expõe API pública estável para consumidores externos.

## 6. Checklist

- [x] Caracterização congelada antes do move
- [x] TDD ratchet RED→GREEN
- [x] Pre-Flight completo
- [x] `audit --wiring --strict`
- [x] `state.md` e backlog atualizados
