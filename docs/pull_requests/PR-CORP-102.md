# PR-CORP-102 -- feat(sprintA): IMP-0114/0115/0116 -- Registro & Documentação

> **Branch**: `feat/IMP-0114-sprint-a-registry-docs`
> **Base**: `main` (`73aaadb`)
> **Ref**: `IMP-0114`, `IMP-0115`, `IMP-0116` (Sprint A)
> **Status**: `IMPLEMENTED`
> **Data**: `2026-12-22`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| IDs | `IMP-0114` + `IMP-0115` + `IMP-0116` |
| Categoria | `MAINTAINABILITY` / `DOCUMENTATION` / `QUALITY` |
| Sprint | A (de A/B/C) |
| Risco | `LOW-MEDIUM` (sem mudança de comportamento de runtime; novo BLOCK no contrato `state-size`) |

## 2. Problema / Limitação Atual

1. `state.md` com 154.947 bytes, apesar de a Seção 2 prometer "Últimas 3 Ondas + Onda Ativa".
2. 67 ADRs em `docs/adr/` sem índice navegável.
3. 7 variáveis `CORP_*` lidas pelo `src/` sem documentação no `.env.example`.

## 3. Mudanças

1. **`state.md` + `docs/history/state_archive_v2.md` + `quality/contract_enforcer.py`** (`IMP-0114`):
   31 ondas concluídas e 100 linhas antigas de changelog movidas sem perda para o arquivo histórico
   (123.782 bytes); `state.md` reduzido a **31.845 bytes**; novo contrato `state-size` (BLOCK acima de
   `STATE_SIZE_CEILING_BYTES = 45_000`, ratchet documentado).
2. **`scripts/generate_adr_index.py` + `docs/adr/INDEX.md`** (`IMP-0115`): gerador determinístico com
   modo `--check`; índice com os 67 ADRs (número, título, link).
3. **`.env.example`** (`IMP-0116`): documentadas `CORP_GIT_TIMEOUT`, `CORP_MCP_STDIO_TIMEOUT`,
   `CORP_TEST_TIMEOUT`, `CORP_PREPUSH_WORKERS`, `CORP_DISABLE_ONNX_CACHE`,
   `CORP_STRUCTURAL_BUDGET` e `CORP_S1_CONFIDENCE_FLOOR`.

## 4. TDD (RED → GREEN)

`tests/test_sprint_a_registry_docs.py` (novo, 6 testes) + 2 testes em
`tests/test_contract_enforcer_auto_pipeline.py`:

- RED confirmado: **6 failed, 2 passed** (teto do state, arquivo v2 ausente, índice/gerador ausentes,
  env vars faltantes e contrato `state-size` inexistente).
- GREEN: **26 passed** (arquivo do Sprint A + `test_contract_enforcer_auto_pipeline.py` completo).

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| `pytest` (Sprint A + contratos) | **26 passed** |
| `mypy .` | **0 erros** (207 arquivos) |
| `ruff check` + `format --check` | **0 erros** (398 arquivos) |
| Secret scan | **0 vazamentos** |
| `audit --contracts` | **PASS** (WARN: state-dirty em obra; adr-sections pré-existentes) |
| `audit --structure` | **PASS** |
| `audit --wiring --strict` | **PASS** (auto-wiring + strict test verification) |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: `state.md`/histórico (conteúdo preservado em arquivo), contrato do Stop hook,
  índice de docs. Nenhum comportamento de runtime é alterado.
- **Rollback**: revert do PR; o arquivo histórico pode ser reanexado ao `state.md`.
- **Riscos**: o novo `state-size` BLOCK exige turnover disciplinado; teto de 45 KB tem folga de ~13 KB
  sobre o tamanho atual.

## 7. Checklist

- [x] Itens aprovados pelo usuário
- [x] TDD RED -> GREEN (8 testes novos)
- [x] backlog + state.md + este documento
- [ ] Pre-Flight final (pre-push no push da branch)
