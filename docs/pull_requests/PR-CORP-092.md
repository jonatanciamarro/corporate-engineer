# PR-CORP-092 -- fix(quality): IMP-0084 -- Contrato state-branch aceita drift pós-merge

> **Branch**: `fix/IMP-0084-state-branch-merged-drift`
> **Base**: `main` (`fdba300`, merge do [PR #116](https://github.com/jonatanciamarro/corporate-engineer/pull/116))
> **Ref**: `IMP-0084`, `ADR-058`
> **Status**: `IMPLEMENTED` (Gates auto-aprovados pelo usuário em 2026-12-14)
> **Data**: `2026-12-14`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0084` |
| Categoria | `GOVERNANCE` / `RELIABILITY` |
| Título | `state-branch` não deve bloquear quando a branch registrada já foi mergeada no HEAD |
| Branch | `fix/IMP-0084-state-branch-merged-drift` |
| Risco | `LOW` (afrouxa só o caso comprovadamente mergeado) |

Fase 0 executada antes da implementação (`refiner -> contexto -> o-que-voce-faria
D3/CONFIRM -> mentor`, `PhaseContractAuditor` **PASS**). Gates auto-aprovados.

## 2. Problema / Limitação Atual

Depois de cada merge, `main` contém um `state.md` que registra a branch recém-
mergeada. O contrato `state-branch` (`IMP-0065`/`ADR-058`) comparava o registro
estritamente com `HEAD`, então todo hook/audit na `main` acusava
`state.md registra 'X' mas HEAD está em 'main'` -- um falso positivo estrutural
(aceitar o drift exige commit na `main`, que o `branch-discipline` proíbe).

## 3. Mudanças

1. **`quality/contract_enforcer.py`**: `_check_state_sync` só adiciona a
   violação `state-branch` quando a branch registrada difere do HEAD **e não**
   é ancestral dele (checagem inline com `git merge-base --is-ancestor`, sem
   novo método -- o baseline estrutural da classe `ContractEnforcer` foi
   respeitado em vez de inflado). Repo sem git ou branch desconhecida mantêm o
   comportamento anterior (bloquear).
2. **Governança**: `IMP-0084` no backlog, `state.md`, este documento.

## 4. TDD (RED → GREEN)

`tests/test_contract_enforcer_auto_pipeline.py` (+2 testes; RED confirmado com o
caso mergeado falhando antes da implementação):

- branch registrada já mergeada em HEAD -> **sem** violação `state-branch` BLOCK;
- branch registrada desconhecida/não mergeada -> continua BLOCK;
- suíte do contrato: **18 passed**.

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| Smoke serial `-m "not slow"` | **675 passed, 0 failed**, 223 deselected, 132.66 s |
| `ruff check .` / `ruff format --check .` | **0 erros** / 375 arquivos formatados |
| `mypy .` | **0 erros** (197 arquivos) |
| `audit --wiring` / `--structure` / `--contracts` | **PASS** / **PASS** / **PASS** (baseline estrutural respeitado: checagem inline, sem método novo) |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: `contract_enforcer.py` e o teste do contrato.
- **Rollback**: revert do PR restaura a comparação estrita.
- **Riscos**: uma branch mergeada e depois reaberta com trabalho novo não seria detectada por nome -- o conteúdo continua coberto pelos demais contratos (state-stale, pr-document, branch-discipline).

## 7. Checklist

- [x] Fase 0 na ordem (contratos PASS); Gates auto-aprovados
- [x] TDD RED -> GREEN (2 testes)
- [x] state.md + backlog + este documento
- [x] Pre-Flight final (smoke serial 675 passed, zero falhas; Ruff 0; Mypy 0 [197]; Wiring/Structure/Contracts PASS)
