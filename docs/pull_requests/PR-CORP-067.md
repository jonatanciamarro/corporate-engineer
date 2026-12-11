# PR-CORP-067 -- feat(quality): IMP-0069 -- Orçamento Estrutural com Ratchet (ADR-061)

> **Branch**: `feat/IMP-0069-structural-budget-ratchet`
> **Base**: `main` (`b5a6d2a`, pós-merge `PR #76`/`#77`)
> **ADR**: `docs/adr/ADR-061-god-file-decomposition-and-structural-budget.md`
> **Data**: `2026-12-11`
> **Pre-Flight**: `APPROVED (full 772 passed | Ruff 0 [302 files formatted] | Mypy 0 [158] | Secrets 0 | audit --wiring --strict PASS | reachability 51 modules 0 orphans | audit --structure PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0069` |
| Categoria | `QUALITY` / `GOVERNANCE` |
| Título | Orçamento Estrutural com Ratchet (`ruff` C901/PLR + verificador AST no Quality Gate) |
| ADR | `ADR-061` |
| Branch | `feat/IMP-0069-structural-budget-ratchet` |
| Risco | `HIGH` (contratos de qualidade, gate e catálogo MCP) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Suíte completa (`pytest`) | PASS | `772 passed in 286.44s` |
| Ruff check / format | PASS | `All checks passed!` / `302 files already formatted` |
| Mypy | PASS | `0 issues` em `158` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Wiring / Reachability | PASS | strict PASS; `51` módulos, `0` órfãos, `0` CLI-only |
| Structural Budget | PASS | `audit --structure` com baseline de `27` violações congeladas |

## 3. Resumo das Mudanças

1. **Contratos (`models.py`)**: `StructuralBudgetSeverity`, `StructuralBudgetViolation` e
   `StructuralBudgetReport` (`_FrozenDTO`; `passed` como `computed_field` — `WARN` nunca bloqueia).
2. **Motor (`quality/structural_budget.py`, novo)**: auditoria 100% AST medindo arquivo/função/classe;
   tetos arquivo `FAIL > 800` / `WARN > 400`, função `FAIL > 120`, classe `FAIL > 15` métodos;
   baseline JSON com ratchet (`baseline_growth` = FAIL, `baseline_stale` = WARN);
   kill switch `CORP_STRUCTURAL_BUDGET=off`.
3. **Ratchet ruff (`pyproject.toml`)**: `C901=10`, `PLR0915=60`, `PLR0912=12`; ofensores atuais
   congelados em `per-file-ignores` (27 arquivos; nunca adicionar novos).
4. **6 elos**: `QualityGateRunner.run_structure_audit()`, CLI `audit --structure`,
   tool MCP read-only `structure_audit` (24ª), domínio `quality` no `ContextAwarePromptRefiner`,
   export em `quality/__init__.py` e baseline versionado em
   `.agents/orchestration/structural-budget-baseline.json`.
5. **ADR-061**: status atualizado para Aceito (Gate 1 em 2026-12-11).

## 4. Contratos

```python
class StructuralBudgetSeverity(str, Enum):
    WARN = "WARN"
    FAIL = "FAIL"


class StructuralBudgetViolation(_FrozenDTO):
    rule: str
    path: str
    symbol: str = ""
    measured: int
    limit: int
    severity: StructuralBudgetSeverity


class StructuralBudgetReport(_FrozenDTO):
    violations: tuple[StructuralBudgetViolation, ...] = ()
    baseline_size: int = 0
    files_scanned: int = 0
    timestamp: str

    @computed_field
    @property
    def passed(self) -> bool: ...
```

## 5. TDD & Evidências

- `tests/test_structural_budget.py` (11 testes, RED confirmado antes da implementação): DTOs
  congelados, medição AST (arquivo/função/classe), `WARN` não bloqueia, ratchet (congelamento,
  crescimento, stale), kill switch, integração no `QualityGateRunner`, CLI, MCP read-only,
  refiner/exports/ratchet ruff e o repositório real respeitando o baseline.
- Red Team (`dialectic`): `VERIFIED`, `0` vulnerabilidades. A matriz de caos `CHAOS-001`
  (cancellation/cleanup) permanece no tier de resiliência do projeto; o auditor é read-only
  (sem subprocessos/threads próprios).

## 6. Riscos & Rollback

- **Riscos**: `per-file-ignores` é por arquivo (complexidade pode crescer dentro dos congelados) —
  mitigado pelo ratchet AST de LOC/classe e pelo follow-up de calibração; baseline pode mascarar
  piora — mitigado pela regra de não-crescimento.
- **Rollback**: `CORP_STRUCTURAL_BUDGET=off` desliga o budget AST; `git revert` do PR remove o
  ratchet ruff e o baseline.

## 7. Checklist

- [x] TDD RED→GREEN
- [x] Pre-Flight completo
- [x] `audit --wiring --strict` + reachability
- [x] `state.md` e backlog atualizados
- [x] ADR-061 aceito
