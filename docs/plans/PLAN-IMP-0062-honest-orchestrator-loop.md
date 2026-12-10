# Plano Técnico (`plan_v2`) — Sprint 4 / `IMP-0062`: Orquestrador Principal Honesto & Loop Real de Execução

- **ADR Base**: [ADR-057-honest-gates-real-tdd-and-execution-loop.md](../adr/ADR-057-honest-gates-real-tdd-and-execution-loop.md)
- **Branch**: `feat/IMP-0062-honest-orchestrator-loop`
- **Risco**: `HIGH` (gates de decisão, execução de testes e loop de implementação)

---

## 1. Declaração do Problema & KPIs de Sucesso

O `AutonomousEngineeringGraph` auto-aprova Gates, não executa o teste RED, reporta `SUCCESS`/`DELIVER` em simulação e mantém stubs mortos (`execute_step`, `ExecutionGraph`). A Sprint 4 transforma o grafo em um orquestrador honesto.

**KPIs de Aceitação**:
- `gate_handler=None` sem `--auto-approve-gates` → Gate **DENY** em 100% dos casos; com a flag, o auto-approve é registrado e nunca sobrepõe advisor `DENY`.
- `step_tdd` só avança com RED observado; teste verde antes da implementação mantém a fase `TDD` com erro explícito.
- `dry_run`/sem executor → `DRY_RUN_SIMULATED`/`SIMULATED_NO_EXECUTOR`, com `final_phase != DELIVER`.
- Após 3 ciclos `AUDIT -> IMPLEMENT` reprovados → `FAILED`, `final_phase=AUDIT`, sem entrega.
- `execute_step` não usa alvos fixos; `ExecutionGraph` executa um laço real e limitado.
- Suíte smoke, Ruff, Mypy, secrets e `audit --wiring --strict` com **0 erros**.

---

## 2. Matriz de Trade-offs

| Critério | Opção A (Recomendada): contratos honestos no grafo atual | Opção B: só corrigir o status | Opção C: framework externo de workflow |
|---|---|---|---|
| **Arquitetura** | `RunExecutionStatus`, gate fail-closed, TDD executor, retry contabilizado | Troca de string | Migração para engine externa |
| **Latência** | + pytest cirúrgico no TDD (timeout) | Nula | Overhead de framework |
| **Custo / Dependências** | Zero novas | Zero | Nova dependência |
| **Complexidade** | Média-alta | Baixa | Alta |
| **Tolerância a Falhas** | Alta (fail-closed + teto de retries) | Baixa | Média |
| **Observabilidade** | Alta (`gate_history`, `TestResult`, status explícito) | Baixa | Média |

---

## 3. Contratos Formais & DTOs (`models.py`)

```python
class RunExecutionStatus(str, Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    AUDIT_FAILED = "AUDIT_FAILED"
    BUDGET_EXCEEDED = "BUDGET_EXCEEDED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    DRY_RUN_SIMULATED = "DRY_RUN_SIMULATED"
    SIMULATED_NO_EXECUTOR = "SIMULATED_NO_EXECUTOR"


class RunExecutionReport(_FrozenDTO):
    # campos existentes preservados...
    status: RunExecutionStatus = RunExecutionStatus.SUCCESS


class GateHumanDecision(_FrozenDTO):
    # campos existentes preservados...
    auto_approved: bool = False
```

---

## 4. Modelagem de Ameaças (STRIDE) & Chaos Matrix

| Eixo | Risco | Invariante | Cenário TDD |
|---|---|---|---|
| **Spoofing** | Auto-approve finge decisão humana | `auto_approved=True` e `decided_by` explícitos | `test_gate_without_handler_denies_by_default` |
| **Tampering** | Status do relatório adulterado em dry-run | Status derivado do modo real, nunca constante | `test_dry_run_never_reports_success_or_deliver` |
| **Repudiation** | Retry sem rastro | Cada tentativa gera checkpoint e warning | `test_audit_retry_limit_records_attempts` |
| **Information Disclosure** | Log de saída de teste com segredo | Saída truncada e sanitizada pelo secret scanner | `test_tdd_output_is_truncated_and_sanitized` |
| **Denial of Service** | Teste travado no `step_tdd` | Timeout + kill em `finally` | `test_tdd_timeout_is_bounded` |
| **Elevation of Privilege** | Advisor DENY ignorado | Auto-approve nunca sobrepõe DENY | `test_auto_approve_never_overrides_advisor_deny` |

---

## 5. Rollback & Blast Radius

- **Blast Radius**: `orchestrator/graph.py`, `models.py`, `cli/commands/orchestrator.py`, `mcp/server.py`, `prompt/refiner.py`, `tests/`.
- **Rollback**: `git revert` dos commits da branch; `--auto-approve-gates` restaura o fluxo não interativo em runtime.
- **Compatibilidade**: `RunExecutionStatus` é `str Enum` (comparável aos valores antigos); campos novos têm default.

---

## 6. Roteiro Cirúrgico

1. **Contratos** (`models.py`): `RunExecutionStatus`, `auto_approved`, exports.
2. **Gates** (`graph.py`): `_evaluate_gate_handler` fail-closed + flag; nunca sobrepor `DENY`; registrar em `gate_history`.
3. **TDD** (`graph.py`): executor pytest com timeout, `TestResult`, bloqueio sem RED, modo simulado explícito.
4. **Loop** (`graph.py`): retry `AUDIT -> IMPLEMENT` com teto 3, checkpoints e status final.
5. **Relatório**: status/`final_phase` honestos; CLI `--auto-approve-gates`.
6. **Stubs**: `execute_step` por estado real; `ExecutionGraph` como runner limitado.
7. **Testes**: `tests/test_honest_orchestrator_loop.py` cobrindo gates, TDD RED/GREEN, dry-run, retry, stubs e concorrência.

---

## 7. Síntese Pedagógica (`staff-mentor`)

- **Analogia**: um semáforo que fica verde sozinho quando o controlador falha é pior que um semáforo vermelho. Gate sem handler deve fechar, não abrir.
- **Deep-dive**: separar *evidência* (teste executado), *decisão* (gate) e *estado* (fase) evita que uma simulação se disfarce de entrega; o teto de retries impede loops infinitos com custo oculto.
- **STAR**: Situação: grafo entregava `SUCCESS` simulado e Gate aberto sem decisão. Ação: status tipado, RED real, retry limitado e stubs substituídos. Resultado: pipeline honesto, testável e determinístico.
