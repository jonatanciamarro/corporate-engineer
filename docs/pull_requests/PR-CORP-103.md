# PR-CORP-103 -- feat(sprintB): IMP-0117/0118/0119 -- CI & Confiabilidade

> **Branch**: `feat/IMP-0114-sprint-a-registry-docs` (stack do programa A/B/C)
> **Base**: `main` (`73aaadb`)
> **Ref**: `IMP-0117`, `IMP-0118`, `IMP-0119` (Sprint B)
> **Status**: `IMPLEMENTED`
> **Data**: `2026-12-22`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| IDs | `IMP-0117` + `IMP-0118` + `IMP-0119` |
| Categoria | `RELIABILITY` / `SECURITY` / `QUALITY` / `CI/CD` |
| Sprint | B (de A/B/C) |
| Risco | `LOW` (configuração de CI; nenhum runtime alterado) |

## 2. Problema / Limitação Atual

1. Todo o CI rodava em `ubuntu-latest`, apesar de o alvo operacional ser Windows.
2. Nenhuma varredura de CVEs em dependências e nenhum Dependabot.
3. Flakes eram redescobertos só quando quebravam o pre-push.

## 3. Mudanças

1. **`.github/workflows/ci.yml`** (`IMP-0117`): `concurrency` com `cancel-in-progress`,
   `timeout-minutes` em todos os jobs e job `windows-smoke` (`windows-latest`, tier
   `not slow`, `-n auto --dist loadgroup`).
2. **`ci.yml` + `.github/dependabot.yml` + `pyproject.toml`** (`IMP-0118`):
   `pip-audit --skip-editable` no job principal; Dependabot semanal para `pip` e
   `github-actions`; `pip-audit` e `pytest-randomly` nos dois registros de dev deps.
3. **`.github/workflows/flaky-nightly.yml`** (`IMP-0119`): tier smoke executado 2× com
   ordem aleatória (`-p randomly`), diff por JUnit XML e candidatos publicados em
   `flaky-candidates.txt` (artifact); nunca bloqueia o CI.

## 4. TDD (RED → GREEN)

`tests/test_sprint_b_ci_reliability.py` (novo, 5 testes):

- RED confirmado: **5 failed** (sem `concurrency`, sem job Windows, sem `pip-audit`/Dependabot,
  sem dev deps, sem workflow noturno).
- GREEN: **11 passed** (Sprint B + Sprint A juntos).

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| `pytest` (Sprint A + B) | **11 passed** |
| `ruff check` + `format --check` | **0 erros** |
| YAML (`ci`, `flaky-nightly`, `dependabot`) | **parse OK** |
| Smoke tier | **712 passed** (97,48 s) |
| Mypy / wiring / contracts / structure | no pre-push desta branch |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: apenas configuração de CI e documentação do backlog; nenhum módulo de runtime.
- **Rollback**: revert do PR; o `pip-audit` bloqueante pode ser rebaixado a `continue-on-error`
  se um advisory sem fix travar o CI (allowlist justificada é a alternativa preferida).
- **Riscos**: runner Windows mais lento; `pip-audit` exige rede no CI.

## 7. Checklist

- [x] Itens aprovados pelo usuário
- [x] TDD RED -> GREEN (5 testes)
- [x] backlog + state.md + este documento
- [ ] Pre-Flight final (pre-push no push da branch)
