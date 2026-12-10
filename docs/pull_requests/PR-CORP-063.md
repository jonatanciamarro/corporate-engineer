# PR-CORP-063 -- feat(quality): IMP-0065 -- Auto-Pipeline Enforcement: Contratos Executáveis para Fases, Gates e Registros (ADR-058)

> **Branch**: `feat/IMP-0065-auto-pipeline-enforcement`
> **Base**: `main` (`a6f0296`, pós-merge `PR #73`)
> **ADR**: `docs/adr/ADR-058-auto-pipeline-enforcement-contracts.md`
> **Plano**: `docs/plans/PLAN-IMP-0065-auto-pipeline-enforcement.md`
> **Data**: `2026-12-10`
> **Pre-Flight**: `APPROVED (smoke 509 passed / 223 slow deselected | full 732 passed | Ruff 0 [290] | Mypy 0 [154] | Secrets 0 | audit --reality PASS | audit --wiring --strict PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0065` |
| Categoria | `GOVERNANCE` / `ORCHESTRATION` / `QUALITY` |
| Título | Auto-Pipeline Enforcement — Contratos Executáveis para Fases, Gates e Registros |
| ADR | `ADR-058` |
| Branch | `feat/IMP-0065-auto-pipeline-enforcement` |
| Risco | `HIGH` (hooks de commit/push/Stop e governança de registros) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Smoke (`pytest -m "not slow"`) | PASS | `509 passed, 223 deselected in 88.00s` |
| Suíte completa (`pytest`) | PASS | `732 passed in 253.25s` |
| Ruff check / format | PASS | `All checks passed!` / `290 files already formatted` |
| Mypy | PASS | `0 issues` em `154` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Reality Audit | PASS | `6 REAL_ENFORCED` + `1 DETERMINISTIC_PROXY` |
| Wiring / Reachability | PASS | `audit --wiring --strict --test-marker "not slow"` PASS |

## 3. Resumo das Mudanças

1. **Motor (`quality/contract_enforcer.py`)**: `ContractEnforcer` declarativo, offline e sob `RLock`, com helpers git limitados por timeout e sete contratos:
   - `branch-discipline`: proíbe commit em `main`/`master` e exige `<tipo>/<slug>`.
   - `conventional-commit`: valida o assunto do commit.
   - `pr-document`: branch à frente da base exige `docs/pull_requests/PR-CORP-*.md` alterado.
   - `state-sync`: bloqueia divergência de branch no `state.md`; avisa métricas antigas/working tree sujo.
   - `adr-integrity`: numeração única, seções obrigatórias e status `Proposto` com ticket já implementado.
   - `registry-truth`: classes/caminhos do `integration-registry.md` validados por AST real.
   - `agents-reachability`: skills `DAILY`, subagentes e comandos referenciados; allowlist versionada com justificativa obrigatória.
2. **Contratos (`models.py`)**: `ContractSeverity`, `ContractViolation`, `ContractAuditReport` (`_FrozenDTO`).
3. **Superfícies**: CLI `audit --contracts [--contracts-scope] [--contracts-message]` e tool MCP read-only `contracts_audit`; exports em `quality/__init__.py` e no topo.
4. **Hooks**: `pre-commit` passa a exigir o contrato de branch; novo `commit-msg` valida Conventional Commits; `session_turnover_gate.py` (`Stop`) bloqueia divergência de branch do `state.md`.
5. **Descoberta real do contrato**: `ADR-055` estava `Proposto` embora o `IMP-0060` já estivesse implementado → status corrigido para `Aceito`.

## 4. Contratos

```python
class ContractSeverity(str, Enum):
    BLOCK = "BLOCK"
    WARN = "WARN"


class ContractViolation(_FrozenDTO):
    contract_id: str
    severity: ContractSeverity
    detail: str
    remediation: str = ""


class ContractAuditReport(_FrozenDTO):
    workspace_root: str
    passed: bool
    violations: list[ContractViolation] = Field(default_factory=list)
    checked_contracts: list[str] = Field(default_factory=list)
    duration_ms: float = 0.0
    timestamp: str = Field(default_factory=lambda: datetime.now(UTC).isoformat())
```

## 5. Evidências de Teste (Fases 2 & 3 - Shift-Left TDD)

- [x] **RED**: `ImportError` do `ContractEnforcer` antes da implementação.
- [x] **GREEN**: `16 passed` em `tests/test_contract_enforcer_auto_pipeline.py`; smoke `509 passed`; suíte completa `732 passed`.
- **Cenários**: branch em `main` bloqueada; branch válida aceita; Conventional Commits; PR doc antes do push; state-sync com bloqueio/aviso; ADR duplicado e status inconsistente; registro mentindo; reachability com allowlist válida/inválida/referenciada; timeout de git fail-closed; 8 audits concorrentes; CLI + MCP; DTOs retrocompatíveis.

## 6. Plano de Rollback & Contingência

- **Código**: `git revert` do commit `e1cb3d6` antes do merge; base preservada em `a6f0296`.
- **Runtime**: remover os hooks instalados (`pre-commit`, `commit-msg`) restaura o fluxo anterior sem tocar no código.
- **Migrações / banco**: N/A.

## 7. Checklist de Merge

- [x] ADR-058 e plano versionados
- [x] TDD RED → GREEN
- [x] Pre-Flight completo (smoke, full, ruff, mypy, secrets, reality, wiring estrito)
- [x] `state.md` e backlog atualizados (`IMP-0065` → `IMPLEMENTED`)
- [ ] Push da branch
- [ ] PR aberto / revisão
