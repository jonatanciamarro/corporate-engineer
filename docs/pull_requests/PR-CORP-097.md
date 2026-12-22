# PR-CORP-097 -- feat(sprint4): IMP-0088/0095/0096/0098 -- Governança & Eval

> **Branch**: `feat/IMP-0088-sprint4-governance-eval`
> **Base**: `main` (`90c1a3a`, merge do [PR #127](https://github.com/jonatanciamarro/corporate-engineer/pull/127))
> **Ref**: `IMP-0088`, `IMP-0095`, `IMP-0096`, `IMP-0098` (Sprint 4)
> **Status**: `IMPLEMENTED`
> **Data**: `2026-12-22`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| IDs | `IMP-0088` + `IMP-0095` + `IMP-0096` + `IMP-0098` |
| Categoria | `GOVERNANCE` / `QUALITY` / `AI` |
| Sprint | 4 de 5 do programa aprovado pelo usuário em 2026-12-22 |
| Risco | `MEDIUM` (contrato novo é WARN-only; calibração é utilitária, sem tocar na semântica viva) |

## 2. Problema / Limitação Atual

1. O backlog acumulava itens `IMPLEMENTED` já mergeados (drift descoberto manualmente).
2. Números do eval podiam divergir do baseline documentado no `ADR-062 §8` sem alarme.
3. O NLI tem ECE alto (0.596 no holdout original; `IMP-0056`/`ADR-062`) e não havia utilitário de calibração.
4. O smoke ao vivo do OpenRouter não tinha forma segura de rodar/pular.

## 3. Mudanças

1. **`contract_enforcer.py`** (`IMP-0088`): o contrato `registry-truth` agora emite
   `backlog-drift` (WARN) quando um item `IMPLEMENTED` tem branch já ancestral do `HEAD`
   (`git merge-base --is-ancestor`, inline). Helpers de módulo preservam o ratchet de
   `class_methods` (17). Os 12 itens dos Sprints 1–3 foram promovidos a `VERIFIED`.
2. **`cli/commands/quality.py`** (`IMP-0088`): `_print_contract_report` exibe WARN mesmo
   quando o audit passa (antes ficavam invisíveis no modo texto).
3. **`system_one/calibration.py` + `CalibrationReport`** (`IMP-0095`): Platt (gradiente em
   log-loss), isotônica (PAVA), ECE e Brier antes/depois; CLI `dataset calibration --input`
   sobre pares `(prob, label)` JSONL. Nenhuma mudança na semântica viva do modelo.
4. **`eval/holdout.py` + CLI `eval-drift`** (`IMP-0096`): parser da tabela do `ADR-062 §8`,
   descoberta do relatório persistido mais recente e comparação com tolerância de 2 pp.
5. **`tests/fixtures/openrouter_chat_completion.json` + smoke ao vivo** (`IMP-0098`):
   fixture sanitizada replayada offline e teste `slow` com skip duplo
   (`CORP_SWARM_LIVE_SMOKE=1` e chave presente).

## 4. TDD (RED → GREEN)

`tests/test_sprint4_governance_eval.py` (novo, 9 testes):
- backlog `IMPLEMENTED` + branch mergeada → WARN `backlog-drift`; não mergeada/`VERIFIED` → sem violação;
- audit em texto mostra WARN mesmo com PASS;
- `eval-drift`: divergência sinalizada; sem relatório → skip estruturado;
- calibração reduz ECE no dataset separável e faz roundtrip do JSONL;
- fixture OpenRouter replayed por `_extract_text`; live smoke skippado sem opt-in/chave.

Resultado: **8 passed, 1 skipped**; golden da superfície `models` regenerado
(`CORP_UPDATE_GOLDEN=1`).

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| `pytest tests/test_sprint4_governance_eval.py` | **8 passed, 1 skipped** |
| `pytest tests/test_models_package_decomposition.py` | **4 passed** (golden atualizado) |
| `mypy` (5 arquivos fonte alterados) | **0 erros** |
| `ruff check` (arquivos alterados) | **0 erros** |
| `audit --wiring` | **PASS** |
| Pre-push strict audit | executado no push desta branch |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: contrato de governança (WARN), utilitário de calibração, CLI de eval, fixture de teste.
- **Rollback**: revert do PR; o contrato novo é WARN-only e não bloqueia pushes.
- **Riscos**: o parser do ADR depende do formato da tabela do `§8` — mudanças no ADR devem
  atualizar o teste; o check de drift usa git (sem git, degrada para "sem drift").

## 7. Checklist

- [x] Itens aprovados pelo usuário
- [x] TDD RED -> GREEN (9 testes no arquivo)
- [x] backlog + state.md + este documento
- [ ] Pre-Flight final (pre-push no push da branch)
