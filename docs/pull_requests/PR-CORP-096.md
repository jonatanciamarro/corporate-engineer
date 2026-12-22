# PR-CORP-096 -- feat(sprint3): IMP-0091/0092/0099/0104 -- CI & Cobertura

> **Branch**: `feat/IMP-0091-sprint3-ci-coverage`
> **Base**: `main` (`8bf5be0`, merge do [PR #126](https://github.com/jonatanciamarro/corporate-engineer/pull/126))
> **Ref**: `IMP-0091`, `IMP-0092`, `IMP-0099`, `IMP-0104` (Sprint 3)
> **Status**: `IMPLEMENTED`
> **Data**: `2026-12-22`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| IDs | `IMP-0091` + `IMP-0092` + `IMP-0099` + `IMP-0104` |
| Categoria | `QUALITY` / `EFFICIENCY` |
| Sprint | 3 de 5 do programa aprovado pelo usuário em 2026-12-22 |
| Risco | `LOW-MEDIUM` (mudanças só em CI/config, nenhum código de produto) |

## 2. Problema / Limitação Atual

1. O job rápido do CI rodava `pytest tests/ -n auto` sem marker e o job `slow-tier`
   rodava `-m slow` de novo -- ~223 testes duplicados por PR.
2. `pytest-cov` existia, mas não havia piso de cobertura nem relatório combinado.
3. O mutation testing existia na CLI e nunca era executado.

## 3. Mudanças

1. **`.github/workflows/ci.yml`**: job rápido com `-m "not slow"`; ambos os jobs coletam
   cobertura (`COVERAGE_FILE=.coverage.fast|slow`, artifact `include-hidden-files`); novo job
   `coverage-gate` (`needs: [pre-flight-gate, slow-tier]`) faz `coverage combine` +
   `coverage report`.
2. **`pyproject.toml`**: `[tool.coverage.run] source = ["src"]` e
   `[tool.coverage.report] fail_under = 85` (baseline medido **87%** em 2026-12-22, suíte
   completa, 904 passed; o piso só sobe).
3. **`.github/workflows/mutation-nightly.yml`**: agendado (`cron`) + `workflow_dispatch`,
   `audit --mutation --max-mutants 30`, resumo do score no log e artifact do relatório JSON.

## 4. TDD (RED → GREEN)

`tests/test_sprint3_ci_coverage.py` (novo, 3 testes -- RED antes dos arquivos/config):
- job rápido exclui o tier slow;
- ambos os tiers publicam dados de cobertura e o gate combinado existe com piso >= 80 em `pyproject`;
- workflow noturno de mutation agendado, manual-dispatchable e limitado por `--max-mutants`.
Resultado: **3 passed**; YAML dos dois workflows validado (`yaml.safe_load`).

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| `pytest tests/test_sprint3_ci_coverage.py` | **3 passed** |
| Baseline de cobertura (suíte completa) | **87%** (904 passed, 348.36 s) |
| `ruff check` / `ruff format --check` (teste novo) | **0 erros** / formatado |
| YAML dos workflows | **OK** |
| Pre-push strict audit | executado no push desta branch |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: apenas `.github/workflows/*` e config de coverage.
- **Rollback**: revert do PR restaura o CI anterior de 2 jobs.
- **Riscos**: `coverage combine` depende dos artifacts dos dois jobs; se um deles falhar o
  gate não roda (comportamento desejado). O piso 85 tem 2 pontos de folga sobre o baseline.

## 7. Checklist

- [x] Itens aprovados pelo usuário
- [x] TDD RED -> GREEN (3 testes)
- [x] backlog + state.md + este documento
- [ ] Pre-Flight final (pre-push no push da branch)
