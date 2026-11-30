# PR-CORP-047 -- feat(orchestrator,cli,agents): IMP-0046 -- Unificação das Fases Completas no Pipeline Principal & FSM (Red Team 1.5, Transcendência 1.6, Re-Verificação 1.7) (ADR-039)

> **Branch**: `feat/IMP-0046-complete-pipeline-phases`
> **Base**: `main`
> **ADR**: `docs/adr/ADR-039-complete-pipeline-phases-and-fsm-dialectic.md`
> **Data**: `2026-11-29`
> **Pre-Flight**: `APPROVED (463/463 PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0046` |
| Categoria | `ORCHESTRATION` / `ARCHITECTURE` |
| Título | Unificação das Fases Completas no Pipeline Principal & FSM (`Red Team 1.5`, `Transcendência 1.6`, `Re-Verificação 1.7 / Chaos Matrix`) |
| ADR | `ADR-039` |
| Branch | `feat/IMP-0046-complete-pipeline-phases` |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Pytest | PASS | `463 passed in 161.13s` -- `EXIT=0` |
| Ruff check | PASS | `All checks passed!` -- `EXIT=0` |
| Ruff format | PASS | `200 files already formatted` -- `EXIT=0` |
| Mypy | PASS | `0 issues` (`112 source files`) -- `EXIT=0` |
| Secret Scanner | PASS | `0 secrets` -- `EXIT=0` |
| CLI Wiring Audit | PASS | Capability Auto-Wiring PASS (`0` órfãos) -- `EXIT=0` |

## 3. Resumo das Mudanças

- **Contratos Imutáveis (`src/corporate_engineer/models.py`)**: `AgentState` (`_FrozenDTO`) estendido com `adversarial_verdict`, `chaos_matrix`, `structural_invariants` e `phase_history` preservando compatibilidade retroativa.
- **FSM Completa (`src/corporate_engineer/orchestrator/graph.py`)**: Adicionados `step_red_team()` (Fase 1.5), `step_transcend()` (Fase 1.6) e `step_reverify()` (Fase 1.7 com bloqueio estrito quando `HARDEN_REQUIRED` sob `strict_adversarial=True`); `execute_step()` percorre as 8 fases (`PLANNING -> RED_TEAM -> TRANSCENDENCE -> REVERIFY -> TDD -> IMPLEMENT -> AUDIT -> DELIVER`), `run_pipeline()` grava checkpoints e propaga `chaos_tdd_scenarios`, e `fsm_to_mermaid()` exporta todas as transições.
- **CLI & Auto-Wiring (`src/corporate_engineer/cli/commands/orchestrator.py`, `src/corporate_engineer/prompt/refiner.py`)**: `DAG_PHASES` e `DAG_TRANSITIONS` atualizados para as 8 fases completas; `ContextAwarePromptRefiner` mapeia termos dialéticos (`red team`, `transcend`, `dialectic`, `reverify`, `chaos`) para `orchestrator` + `adversarial.py`.
- **Protocolo & Skill Unificados (`.agents/`)**: `corp-pipeline-orchestrator.md`, `corp-pipeline/SKILL.md` e `workflow-registry.md` atualizados para refletir o ciclo unificado completo (`Fase 0 -> Fase 1 -> Fase 1.5 Red Team -> Fase 1.6 Transcendência -> Fase 1.7 Re-Verificação & Chaos Matrix -> Gate 1 -> Fase 2 TDD -> Fase 3 Implementação -> Fase 4 Pre-Flight -> Fase 5 / Gate 2 Entrega -> Fase 6 Melhoria Contínua & state.md`).

## 4. Evidência Shift-Left TDD

- **RED**: `tests/test_complete_pipeline_phases.py` (`8 failed` antes da implementação).
- **GREEN**: `463/463 PASS` na suíte completa e `0` erros em Ruff, Mypy, Secret Scanner e `audit --wiring`.
