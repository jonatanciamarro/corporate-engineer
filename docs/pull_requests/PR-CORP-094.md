# PR-CORP-094 -- feat(sprint1): IMP-0089/0093/0094/0103 -- Registro & Sinal de Sessão

> **Branch**: `feat/IMP-0089-sprint1-registry-session-signal`
> **Base**: `main` (`576b565`, merge do [PR #124](https://github.com/jonatanciamarro/corporate-engineer/pull/124))
> **Ref**: `IMP-0089`, `IMP-0093`, `IMP-0094`, `IMP-0103` (Sprint 1)
> **Status**: `IMPLEMENTED`
> **Data**: `2026-12-22`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| IDs | `IMP-0089` + `IMP-0093` + `IMP-0094` + `IMP-0103` |
| Categoria | `MAINTAINABILITY` / `GOVERNANCE` |
| Sprint | 1 de 5 do programa aprovado pelo usuário em 2026-12-22 |
| Risco | `LOW` (docs/config + classificação best-effort no hook) |

## 2. Problema / Limitação Atual

1. 11 logs de sessão não rastreados poluíam o `git status` (`.gitignore` sem regra para a raiz).
2. A célula de Testes da Seção 1 do `state.md` tinha 1000+ palavras e começava com um resultado
   antigo (`538/538`, 2026-12-10); o `SessionStart` exibia exatamente esse prefixo como snapshot.
3. A tabela resumo do backlog parou no `IMP-0054` e duplicava os status das seções detalhadas.
4. O resumo de sessão gritava `(drift)` para branches já mergeadas, embora o contrato (`IMP-0084`)
   já aceite esse caso.

## 3. Mudanças

1. **`.gitignore`**: regra `/*.log` (logs de sessão e artefatos de auditoria nunca versionados).
2. **`state.md`**: linha de Testes compactada com o resultado mais recente primeiro
   (`675 passed smoke`, 2026-12-22) e histórico movido, sem perda, para a Seção 5.
3. **Backlog**: tabela resumo aposentada com nota de fonte única (seções detalhadas).
4. **`session_start.py`**: drift de branch classificado via `git merge-base --is-ancestor`
   (`merged` vs `drift`), degradação best-effort para `drift` quando o git falha.
   Refactor de complexidade (`_format_metric_bits`, `_state_branch_signal`) mantendo Ruff `0`.

## 4. TDD (RED → GREEN)

`tests/test_runtime_honesty_and_wiring.py` (+2 testes, repo git real):
- branch registrada já mergeada no HEAD → `feat/merged-work (merged)`, sem `drift`;
- branch registrada aberta → `feat/open-work (drift)` preservado.
- arquivo completo: **18 passed** (3 testes de `session_start`).

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| `pytest tests/test_runtime_honesty_and_wiring.py` | **18 passed** |
| `ruff check` / `ruff format --check` (arquivos alterados) | **0 erros** / formatado |
| Pre-push strict audit (`audit --strict --test-marker "not slow"`) | executado no push desta branch |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: `.gitignore`, `state.md`, backlog, `session_start.py` + testes.
- **Rollback**: revert do PR; cada item é independente.
- **Riscos**: a classificação `merged` depende do git disponível — sem git o comportamento
  anterior (`drift`) é preservado, nunca pior.

## 7. Checklist

- [x] Itens aprovados pelo usuário (`APPROVED` no backlog)
- [x] TDD RED -> GREEN no `IMP-0103`
- [x] backlog + state.md + este documento
- [ ] Pre-Flight final (pre-push no push da branch)
