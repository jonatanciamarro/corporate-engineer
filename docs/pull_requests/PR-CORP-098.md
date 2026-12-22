# PR-CORP-098 -- feat(sprint5): IMP-0090/0097/0102/0105 -- IA, Integração & Docs

> **Branch**: `feat/IMP-0090-sprint5-ai-integration-docs`
> **Base**: `main` (`fd369cc`, merge do [PR #128](https://github.com/jonatanciamarro/corporate-engineer/pull/128))
> **Ref**: `IMP-0090`, `IMP-0097`, `IMP-0102`, `IMP-0105` (Sprint 5 -- última onda do programa)
> **Status**: `IMPLEMENTED`
> **Data**: `2026-12-22`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| IDs | `IMP-0090` + `IMP-0097` + `IMP-0102` + `IMP-0105` |
| Categoria | `QUALITY` / `RELIABILITY` / `INTEGRATION` / `DOCUMENTATION` |
| Sprint | 5 de 5 do programa aprovado pelo usuário em 2026-12-22 |
| Risco | `LOW` (guarda de teste, cache/backoff bounded, decisões documentadas, docs) |

## 2. Problema / Limitação Atual

1. Testes podiam depender do PATH da máquina ao disparar subprocessos (`IMP-0085` foi o sintoma).
2. Quota free do swarm (HTTP 429) era gasta em cada tentativa, sem cache nem espera.
3. Pendentes do `ADR-067 §5` (`http`, plugin, locais extras) sem decisão final.
4. Sem runbook operacional para incidentes/ambiente quebrado.

## 3. Mudanças

1. **`tests/test_subprocess_hermeticity.py`** (`IMP-0090`): trava AST -- chamadas de subprocesso
   com binário nu exigem `env=` ou entrada justificada no `ALLOWLIST` (hoje: só helpers de git).
2. **`swarm_llm.py`** (`IMP-0097`): `_generate_text_with_quota_backoff` com cache TTL 60 s
   (chave modelo+transporte+prompt, cap de 128) e backoff exponencial (0,5 s/1 s) apenas em
   `http-429`; demais erros propagam na hora. Integrado no executor do Gate.
3. **`ADR-067 §5` + `.gitignore`** (`IMP-0102`): decisão por item -- `http`, empacotamento em
   plugin e locais extras mantidos fora com justificativa (sem consumidor real);
   `.claude/settings.local.json` git-ignored.
4. **`docs/RUNBOOK.md`** (`IMP-0105`): 7 seções acionáveis (ambiente, git travado, pre-push,
   ticket ruim, review, on-call, legado) ancoradas em casos reais.

## 4. TDD (RED → GREEN)

- `tests/test_sprint5_ai_integration.py` (novo, 2 testes): retry só em 429 com sleeps
  `[0.5, 1.0]`, cache hit dentro do TTL e expiração em 61 s; erro 500 não é retentado.
- `tests/test_subprocess_hermeticity.py` (novo, 1 teste): scan AST do diretório `tests/`.
- Suítes do swarm: **36 passed** (executor + openrouter + sprint5).

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| `pytest` das suítes do swarm | **36 passed** |
| `pytest tests/test_subprocess_hermeticity.py` | **1 passed** |
| `ruff check` (arquivos alterados) | **0 erros** |
| Pre-push strict audit | executado no push desta branch |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: executor do swarm (cache/backoff), guarda de teste, ADR e docs.
- **Rollback**: revert do PR; o cache é bounded e o backoff limitado (máx. 1,5 s somado).
- **Riscos**: cache servir resposta velha por até 60 s (mitigado por TTL curto e chave com
  transporte+prompt); o 429 continua caindo no fallback rotulado quando as tentativas esgotam.

## 7. Checklist

- [x] Itens aprovados pelo usuário
- [x] TDD RED -> GREEN (3 testes novos)
- [x] backlog + state.md + este documento
- [ ] Pre-Flight final (pre-push no push da branch)
