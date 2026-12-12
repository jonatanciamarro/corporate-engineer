# PR-CORP-069 -- refactor(orchestrator): IMP-0070 onda 2 -- planejamento/dialética e loop implement-audit em step executors (ADR-061)

> **Branch**: `feat/IMP-0070-graph-phases-wave2`
> **Base**: `main` (`f133ffd`, pós-merge `PR #81`)
> **ADR**: `docs/adr/ADR-061-god-file-decomposition-and-structural-budget.md`
> **Data**: `2026-12-12`
> **Pre-Flight**: `APPROVED (audit --strict PASS | 776 tests collected | Ruff 0 [307 files formatted] | Mypy 0 [160] | Secrets 0 | audit --wiring --strict PASS | reachability 52 modules 0 orphans)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0070` (onda 2) |
| Categoria | `MAINTAINABILITY` / `ARCHITECTURE` |
| Título | Decomposição do `orchestrator/graph.py` -- fases restantes de `run_pipeline` |
| ADR | `ADR-061` |
| Branch | `feat/IMP-0070-graph-phases-wave2` |
| Risco | `HIGH` (loop principal do orquestrador, checkpoints, retry de auditoria) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Suíte completa (`audit --strict`) | PASS | `776` testes coletados, execução completa PASS |
| Ruff check / format | PASS | `All checks passed!` / `307 files already formatted` |
| Mypy | PASS | `0 issues` em `160` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Wiring / Reachability | PASS | strict PASS; `52` módulos, `0` órfãos, `0` CLI-only |

## 3. Resumo das Mudanças

1. **Planejamento + dialética (1→1.5→1.6→1.7)**: `PipelinePhaseExecutor.run_planning_dialectic_phase`
   executa o antecipador, o plano adversarial, Red Team, Transcendência e Re-Verificação com a
   mesma ordem de checkpoints e o retorno antecipado de `REVERIFY` (`AUDIT_FAILED`).
2. **Implement + audit loop**: `run_implement_audit_loop` executa `_run_implement_phase`, probes
   de hardening, checkpoints `cp3`/`cp4`, auditorias `secret`/`wiring`/`pytest`/`eval`, retry
   `AUDIT→IMPLEMENT` limitado e os relatórios terminais (`SIMULATED_NO_EXECUTOR`, falha final).
3. **Helpers no teto estrutural**: `_run_hardening_probes` e `_run_audit_checks` mantêm o código
   novo dentro de `C901=10`/`PLR0912=12` (o próprio ratchet do `IMP-0069` aplicado a si mesmo).
4. **`run_pipeline` 357 → 175 LOC** (total **557 → 175**); ratchet do teste apertado para `175`.

## 4. TDD & Evidências

- Golden de caracterização do PR anterior permanece **idêntico** antes/depois (relatório dry-run,
  sequência de fases dos checkpoints, catálogo MCP) -- oráculo comportamental do move.
- Ratchet RED (`357 > 180`) → GREEN (`175 ≤ 175`).
- Red Team (`dialectic`): `VERIFIED`, `0` vulnerabilidades.

## 5. Riscos & Rollback

- **Riscos**: ordem de checkpoints/rollback e persistência de `secret_ok`/`wiring_ok`/
  `audit_passed` entre o loop e o Gate 2 -- mitigados pelo golden e pelos testes de regressão.
- **Rollback**: `git revert` do PR; `graph_phases.py` é interno, sem API pública estável externa.

## 6. Checklist

- [x] Golden de caracterização preservado
- [x] TDD ratchet RED→GREEN
- [x] Pre-Flight completo (`audit --strict`)
- [x] `audit --wiring --strict` + reachability
- [x] `state.md` e backlog atualizados
