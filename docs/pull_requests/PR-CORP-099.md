# PR-CORP-099 -- feat(sprint6): IMP-0106/0107/0112 -- Registro & Docs

> **Branch**: `feat/IMP-0106-sprint6-docs-registry`
> **Base**: `main` (`ab04222`, merge do [PR #131](https://github.com/jonatanciamarro/corporate-engineer/pull/131))
> **Ref**: `IMP-0106`, `IMP-0107`, `IMP-0112` (Sprint 6 -- 1º do 2º programa)
> **Status**: `IMPLEMENTED`
> **Data**: `2026-12-22`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| IDs | `IMP-0106` + `IMP-0107` + `IMP-0112` |
| Categoria | `MAINTAINABILITY` / `DOCUMENTATION` |
| Sprint | 6 de 8 (1º do 2º programa aprovado em 2026-12-22) |
| Risco | `LOW` (docs-only) |

## 2. Problema / Limitação Atual

1. A célula "Ambiente Local" do `state.md` acumulava 1000+ palavras (mesmo problema que o `IMP-0093` resolveu nos Testes).
2. `CORP_PREPUSH_WORKERS` (`IMP-0087`) não estava documentado no `AGENTS.md`.
3. O `RUNBOOK.md` (`IMP-0105`) não era descoberto a partir do `AGENTS.md`/`README`.

## 3. Mudanças

1. **`state.md`**: linha "Ambiente Local" resumida (`.venv` ativa, `doctor` HEALTHY) com o histórico movido para a Seção 5.
2. **`AGENTS.md`**: `CORP_PREPUSH_WORKERS` documentado nos Comandos (default `auto`, exemplo `=2`) e link do RUNBOOK.
3. **`README.md`**: link do RUNBOOK na seção de Governança & Documentação.

## 4. TDD (RED → GREEN)

Docs-only: sem teste de código; a verificação é o diff preservando o histórico (1.993 chars movidos, 0 perdidos) e os links válidos. `session_start` continua parseando a Seção 1.

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| Pre-push strict audit | executado no push desta branch |
| Secret scan / wiring | PASS (hooks locais) |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: 3 arquivos de documentação.
- **Rollback**: revert do PR.
- **Riscos**: nenhum funcional; o parse do snapshot depende do formato da linha, preservado.

## 7. Checklist

- [x] Itens aprovados pelo usuário
- [x] backlog + state.md + este documento
- [ ] Pre-Flight final (pre-push no push da branch)
