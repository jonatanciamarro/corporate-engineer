# PR-CORP-062 -- feat(orchestrator): IMP-0062 -- Orquestrador Honesto, TDD Real e Loop Limitado (ADR-057)

> **Branch**: `feat/IMP-0062-honest-orchestrator-loop`
> **Base**: `main` (`b67cb30`, pós-merge `PR #72`)
> **ADR**: `docs/adr/ADR-057-honest-gates-real-tdd-and-execution-loop.md`
> **Plano**: `docs/plans/PLAN-IMP-0062-honest-orchestrator-loop.md`
> **Data**: `2026-12-10`
> **Pre-Flight**: `APPROVED (smoke 493 passed / 223 slow deselected | Ruff 0 [285] | Mypy 0 [152] | Secrets 0 | audit --reality PASS | audit --wiring --strict PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0062` |
| Categoria | `ARCHITECTURE` / `ORCHESTRATION` / `RELIABILITY` |
| Título | Orquestrador Principal Honesto & Loop Real de Execução (Sprint 4) |
| ADR | `ADR-057` |
| Branch | `feat/IMP-0062-honest-orchestrator-loop` |
| Risco | `HIGH` (gates de decisão, execução de testes e loop de implementação) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Smoke (`pytest -m "not slow"`) | PASS | `493 passed, 223 deselected in 72.97s` |
| Ruff check / format | PASS | `All checks passed!` / `285 files already formatted` |
| Mypy | PASS | `0 issues` em `152` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Reality Audit | PASS | `6 REAL_ENFORCED` + `1 DETERMINISTIC_PROXY` |
| Wiring / Reachability | PASS | `audit --wiring --strict --test-marker "not slow"` PASS |

## 3. Resumo das Mudanças

1. **Gates fail-closed (`graph.py`)**:
   - Sem `gate_handler`, o Gate **nega** por padrão (`fail-closed-default`).
   - `--auto-approve-gates` permite o fluxo não interativo, marcando `auto_approved=True` e `decided_by="auto-approved-flag"`, com warning no relatório.
   - Um parecer `DENY` do Frontier Staff Advisor **nunca** é sobreposto pelo auto-approve.
2. **TDD real (`step_tdd`)**:
   - Executa o alvo via `pytest` em subprocesso com timeout, saída truncada e sanitizada (`CanonicalSecretScanner`).
   - Só avança para `IMPLEMENT` quando observa **RED**; teste verde antes da implementação mantém a fase `TDD` com erro explícito.
   - `dry_run` registra `SIMULATED` (`TestResult.simulated=True`) sem executar.
   - `GREEN` é validado no `AUDIT`.
3. **Status honesto (`RunExecutionStatus`)**:
   - `DRY_RUN_SIMULATED` e `SIMULATED_NO_EXECUTOR` nunca são `SUCCESS`.
   - `final_phase` reflete a última fase real (sem `DELIVER` fingido em simulação).
   - Valores de Gate (`GATE_1_DENIED`, `GATE_2_DENIED`, `GATE_REPROMPT_LIMIT`) tipados no enum.
4. **Retry `AUDIT -> IMPLEMENT`**:
   - Teto de 3 tentativas via `_resolve_audit_outcome`.
   - Persistindo a falha: `FAILED`, `final_phase=AUDIT`, checkpoint salvo e nenhuma entrega.
5. **Stubs substituídos**:
   - `execute_step` despacha a fase real a partir do estado (sem `tests/test_auto.py`/`src/auto.py`), falhando honestamente quando faltam pré-condições.
   - `ExecutionGraph.run_bounded` executa um laço real e limitado.
6. **CLI**: flag `--auto-approve-gates` no subcomando `run`; dry-run simulado retorna exit code 0 sem se declarar sucesso.

## 4. Contratos (retrocompatíveis)

```python
class RunExecutionStatus(str, Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    AUDIT_FAILED = "AUDIT_FAILED"
    BUDGET_EXCEEDED = "BUDGET_EXCEEDED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    GATE_1_DENIED = "GATE_1_DENIED"
    GATE_2_DENIED = "GATE_2_DENIED"
    GATE_REPROMPT_LIMIT = "GATE_REPROMPT_LIMIT"
    DRY_RUN_SIMULATED = "DRY_RUN_SIMULATED"
    SIMULATED_NO_EXECUTOR = "SIMULATED_NO_EXECUTOR"


class TestResult(_FrozenDTO):
    # campos existentes preservados...
    simulated: bool = False


class GateHumanDecision(_FrozenDTO):
    # campos existentes preservados...
    auto_approved: bool = False
```

## 5. Evidências de Teste (Fases 2 & 3 - Shift-Left TDD)

- [x] **RED**: `ImportError` de `RunExecutionStatus` e falhas de contrato antes da implementação.
- [x] **GREEN**: `12 passed` em `tests/test_honest_orchestrator_loop.py`; `38 passed` nos arquivos de Gate/FSM/runner; `493 passed` na regressão smoke.
- **Cenários**: gate sem handler nega; flag explícita registra; DENY do advisor prevalece; RED obrigatório; teste verde não avança; dry-run simulado; runner real de pytest; status do dry-run; teto de retry; `execute_step` sem alvos fixos; `ExecutionGraph.run_bounded`; DTOs retrocompatíveis.

## 6. Plano de Rollback & Contingência

- **Código**: `git revert` do commit `015d457` (ou da branch) antes do merge; base preservada em `b67cb30`.
- **Runtime**: `--auto-approve-gates` restaura o fluxo não interativo sem reverter código.
- **Migrações / banco**: N/A.

## 7. Checklist de Merge

- [x] ADR-057 e plano Sprint 4 versionados
- [x] TDD RED → GREEN
- [x] Pre-Flight completo (pytest, ruff, mypy, secrets, reality audit, wiring estrito)
- [x] `state.md` e backlog atualizados (`IMP-0062` → `IMPLEMENTED`)
- [ ] Push da branch
- [ ] PR aberto / revisão
