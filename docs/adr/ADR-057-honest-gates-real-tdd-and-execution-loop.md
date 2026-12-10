# ADR-057: Gates Fail-Closed, TDD Real e Loop de Execução Honesto (`IMP-0062`)

- **Status**: Aceito (Gate 1 aprovado em 2026-12-10)
- **Data**: 2026-12-10
- **Ticket / Melhoria**: `IMP-0062` (Sprint 4 de `PLAN-ANTI-THEATER-SPRINTS.md`)
- **Autores**: Corp-Pipeline Master Orchestrator

---

## 1. Contexto & Evidência no Código

1. **Gates auto-aprovados (`orchestrator/graph.py`, `_evaluate_gate_handler` linhas 405-440)**: com `gate_handler=None`, o grafo cria `GateHumanDecision(action=CONFIRM, decided_by="auto-non-interactive")` e segue. Um parecer `DENY` do `FrontierStaffAdvisor` não é sequer consultado nesse caminho.
2. **TDD de fachada (`step_tdd` linhas 252-267)**: apenas anexa a string do arquivo em `state.test_files` e avança para `IMPLEMENT`. Nenhum teste é executado, nenhum RED é observado.
3. **`SUCCESS` cosmético (`run_pipeline` linhas 999-1015)**: `dry_run=True` (ou ausência de `code_executor`) ainda retorna `status="SUCCESS"` e `final_phase="DELIVER"`, com `is_simulated=True` só como detalhe.
4. **Loop `AUDIT -> IMPLEMENT` não contabilizado**: a FSM declara a transição, mas o `run_pipeline` não mantém teto próprio de tentativas nem consome o resultado do audit para refazer a implementação de forma rastreável.
5. **Stubs mortos (`execute_step` linhas 442-459, `ExecutionGraph` linha 1164)**: `execute_step` usa alvos fixos (`tests/test_auto.py`, `src/auto.py`) e `step_audit(True)`; `ExecutionGraph` é um invólucro oco.

---

## 2. Requisitos Alinhados (`grill-me_v2`, 2026-12-10)

1. **Gates fail-closed**: sem `gate_handler`, o Gate **nega** por padrão. Só avança com handler humano ou flag explícita `--auto-approve-gates`, registrada em `gate_history` e no relatório. Parecer `DENY` do advisor **nunca** é sobreposto por auto-approve.
2. **TDD real**: `step_tdd` executa o teste alvo (`pytest` em subprocesso com timeout) e só avança se houver **RED** pelo motivo esperado; o `GREEN` é validado no `AUDIT`. Em `dry_run`, registra o comando como `SIMULATED` sem executar.
3. **Status honesto**: `dry_run` → `DRY_RUN_SIMULATED`; sem executor → `SIMULATED_NO_EXECUTOR`; nunca `SUCCESS`. `final_phase` é a última fase realmente executada (sem `DELIVER` fingido).
4. **Retry `AUDIT -> IMPLEMENT`**: teto de **3 ciclos**; persistindo a falha, encerra `FAILED` com `final_phase=AUDIT`, checkpoint salvo e nenhum `DELIVER`.
5. **Stubs substituídos**: `execute_step` despacha a fase real a partir do estado (sem alvos fixos) e `ExecutionGraph` vira runner fino e limitado sobre o pipeline.

---

## 3. Opções Consideradas & Decisão

| Opção | Prós | Contras | Decisão |
|---|---|---|---|
| **A (Escolhida)**: Gates fail-closed + TDD executado + status honesto + retry limitado + stubs reais | Fecha as cinco brechas com contratos observáveis e testes determinísticos | Mais superfície em `graph.py`/`models.py` e ajuste de testes legados | **Aceita** |
| **B**: apenas trocar `SUCCESS` por `DRY_RUN_SIMULATED` | Correção mínima e barata | Mantém gates auto-aprovados, TDD de fachada e stubs | Rejeitada |
| **C**: reescrever o grafo com um framework de workflow externo | Modelo pronto de retries/estado | Nova dependência, migração ampla, perda do controle local | Rejeitada |

---

## 4. Decisão & Contratos

```python
class RunExecutionStatus(str, Enum):
    SUCCESS = "SUCCESS"
    FAILED = "FAILED"
    AUDIT_FAILED = "AUDIT_FAILED"
    BUDGET_EXCEEDED = "BUDGET_EXCEEDED"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    DRY_RUN_SIMULATED = "DRY_RUN_SIMULATED"
    SIMULATED_NO_EXECUTOR = "SIMULATED_NO_EXECUTOR"


class GateHumanDecision(_FrozenDTO):
    # campos existentes preservados...
    auto_approved: bool = False
```

- `RunExecutionReport.status`: passa a usar `RunExecutionStatus` (str Enum, comparável aos valores antigos) e `final_phase` reflete a última fase real.
- CLI `run`: nova flag `--auto-approve-gates` (registrada em `details["auto_approved_gates"]` e `warnings`).
- `_evaluate_gate_handler(..., allow_auto_approve: bool = False)`: sem handler e sem flag → `DENY`; com flag e advisor `DENY` → continua `DENY`.
- `step_tdd(test_file, *, executor=None, timeout_seconds=...)`: executa, grava `TestResult` e, se o teste passar antes da implementação, marca `state.error` e mantém a fase `TDD` (sem avançar).
- `run_pipeline`: contador `audit_retries` (máx. 3), status final explícito e checkpoint por tentativa.
- `execute_step`: despacho por fase usando o estado real; `ExecutionGraph`: laço limitado chamando `execute_step` até `DELIVER`, `FAILED` ou orçamento.

---

## 5. Consequências, Blast Radius & Rollback

- **Positivas**: nenhum Gate abre sem decisão explícita; TDD deixa de ser decorativo; relatório não mente sobre simulação; retries têm custo e desfecho conhecidos.
- **Negativas / Riscos**: execuções não interativas passam a exigir `--auto-approve-gates` (mudança intencional); o `step_tdd` real adiciona latência do pytest (mitigada por timeout e marker cirúrgico).
- **Blast Radius**: `orchestrator/graph.py`, `models.py`, `cli/commands/orchestrator.py`, `mcp/server.py` (se o checkpoint expuser status), `prompt/refiner.py`, `tests/`.
- **Rollback**: `git revert` dos commits da branch `feat/IMP-0062-honest-orchestrator-loop`; em runtime, `--auto-approve-gates` restaura o fluxo não interativo sem reverter código.

---

## 6. Follow-ups

- Integrar o `PhaseContractAuditor` como pré-condição de Gate (ADR-054).
- Executar a Chaos Matrix no AUDIT (Sprint 2/3) antes do Gate 2.

## 7. Referências

- `docs/plans/PLAN-ANTI-THEATER-SPRINTS.md` (Sprint 4)
- `docs/plans/PLAN-IMP-0062-honest-orchestrator-loop.md`
- `ADR-039` (FSM completa), `ADR-046` (verificação honesta), `ADR-055` (anti-auto-certificação)
