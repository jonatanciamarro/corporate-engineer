# PR-CORP-065 -- feat(swarm,gate): IMP-0067 -- Swarm Ativo nos Gates & Integração ECC (ADR-060)

> **Branch**: `feat/IMP-0067-swarm-active-gates-ecc`
> **Base**: `main` (`7127440`, pós-merge `PR #75`)
> **ADR**: `docs/adr/ADR-060-swarm-active-gates-and-ecc-integration.md`
> **Plano**: `docs/plans/PLAN-IMP-0067-swarm-active-gates-ecc.md`
> **Data**: `2026-12-10`
> **Pre-Flight**: `APPROVED (full 761 passed | Ruff 0 [298] | Mypy 0 [156] | Secrets 0 | audit --reality PASS | audit --wiring --strict PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0067` |
| Categoria | `ORCHESTRATION` / `CAPABILITY` / `RELIABILITY` |
| Título | Swarm Ativo nos Gates & Integração ECC |
| ADR | `ADR-060` |
| Branch | `feat/IMP-0067-swarm-active-gates-ecc` |
| Risco | `HIGH` (Gates de decisão, consenso multiagente e contratos de agente) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Suíte completa (`pytest`) | PASS | `761 passed in 261.62s` |
| Ruff check / format | PASS | `All checks passed!` / `298 files already formatted` |
| Mypy | PASS | `0 issues` em `156` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Reality Audit | PASS | `6 REAL_ENFORCED` + `1 DETERMINISTIC_PROXY` |
| Wiring / Reachability | PASS | `audit --wiring --strict --test-marker "not slow"` PASS |

## 3. Resumo das Mudanças

1. **Swarm nos Gates (`orchestrator/graph.py`)**:
   - `step_gate_1`/`step_gate_2` executam `run_consensus` após o advisory do frontier e antes do mentor.
   - Consenso anexado ao `GateAdvisoryReport` (`swarm_executed`, `swarm_outcome`, `swarm_consensus_summary`, `swarm_roles_skipped`).
   - `REJECTED` rebaixa a recomendação para `REPROMPT` (ou `DENY` quando há papel `SKIPPED`); `--auto-approve-gates` só confirma `CONFIRM`.
2. **ECC consumido em runtime (`orchestrator/swarm.py`)**:
   - `_load_role_contract()` carrega `.agents/agents/<role>.md` confinado ao workspace; `ROLE_SPECIALIZATIONS` é fallback declarado.
   - `_route_skills()` usa `SystemOneSkillRouter` sobre `DAILY`+`LIBRARY`, injeta as top 2 skills truncadas no contrato e registra `selected_skills`.
   - `default_gate_executor()` produz o parecer determinístico consumindo contrato + skills.
3. **Prompts MCP (`mcp/server.py`)**: `prompts/list` + `prompts/get` para 8 workflows curados (`pipeline`, `plan`, `review`, `python-review`, `test-coverage`, `feature-dev`, `sysinit`, `preflight`), com `task` opcional e path confinado.
4. **Reachability honesto (`quality/wiring_auditor.py`)**: removida a subtração `mcp_live - hook_live`; um módulo pode servir aos dois planos (o hub é usado por hooks de Gate e por tools MCP), sem esconder raízes MCP.
5. **Contratos (`models.py`)**: `SwarmGateOutcome`, `SwarmMember.role_contract/selected_skills`, `SwarmTaskResult.selected_skills` e campos do advisory, todos retrocompatíveis.

## 4. Contratos

```python
class SwarmGateOutcome(str, Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    INSUFFICIENT = "INSUFFICIENT"


class SwarmMember(BaseModel):
    # campos existentes preservados...
    role_contract: str = ""
    selected_skills: list[str] = Field(default_factory=list)


class SwarmTaskResult(_FrozenDTO):
    # campos existentes preservados...
    selected_skills: list[str] = Field(default_factory=list)


class GateAdvisoryReport(_FrozenDTO):
    # campos existentes preservados...
    swarm_executed: bool = False
    swarm_outcome: SwarmGateOutcome = SwarmGateOutcome.INSUFFICIENT
    swarm_consensus_summary: str = ""
    swarm_roles_skipped: int = 0
```

## 5. Evidências de Teste (Fases 2 & 3 - Shift-Left TDD)

- [x] **RED**: falhas de contrato antes da implementação (campos e rotas de prompt ausentes).
- [x] **GREEN**: `13 passed` em `tests/test_swarm_gate_ecc_integration.py`; `115 passed` nas suítes de regressão MCP/Swarm/Gate; `761 passed` na suíte completa.
- **Cenários**: contrato de agente carregado/fallback/traversal, skill routing top-2, falha do router degradada, consenso registrado no Gate, `REJECTED` rebaixando recomendação, auto-approve sem confirmar `REPROMPT`, consenso sem aprovar com `SKIPPED`, prompts MCP (lista/get/traversal), concorrência (8 threads) e DTOs retrocompatíveis.

## 6. Plano de Rollback & Contingência

- **Código**: `git revert` do commit `bd20d98` antes do merge.
- **Runtime**: injetar `hub`/`role_executor` explícitos reproduz o comportamento anterior sem editar código.
- **Migrações / banco**: N/A.

## 7. Checklist de Merge

- [x] ADR-060 e plano versionados
- [x] TDD RED → GREEN
- [x] Pre-Flight completo (full, ruff, mypy, secrets, reality, wiring estrito)
- [x] `state.md` e backlog atualizados (`IMP-0067` → `IMPLEMENTED`)
- [ ] Push da branch
- [ ] PR aberto / revisão
