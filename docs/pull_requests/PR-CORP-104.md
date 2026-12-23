# PR-CORP-104 -- feat(sprintC): IMP-0120/0121/0122/0123 -- IA & Harness

> **Branch**: `feat/IMP-0114-sprint-a-registry-docs` (stack do programa A/B/C)
> **Base**: `main` (`73aaadb`)
> **Ref**: `IMP-0120`, `IMP-0121`, `IMP-0122`, `IMP-0123` (Sprint C)
> **Status**: `IMPLEMENTED`
> **Data**: `2026-12-22`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| IDs | `IMP-0120` + `IMP-0121` + `IMP-0122` + `IMP-0123` |
| Categoria | `RELIABILITY` / `INTEGRATION` / `AI` / `GOVERNANCE` |
| Sprint | C (de A/B/C) |
| Risco | `MEDIUM` (guarda de rede global na suíte; extensão de janela do extrator; holdout novo) |

## 2. Problema / Limitação Atual

1. Nada impedia um teste de abrir socket externo (hermeticidade só por convenção).
2. O `/sysinit` não enxergava a prontidão do executor LLM dos Gates.
3. O único split grande (v2) combina `val` + `test` e pode ter informado seleção.
4. Módulos legitimamente só-CLI não tinham allowlist explícita (pendência do `IMP-0054`).

## 3. Mudanças

1. **`tests/conftest.py` + `pyproject.toml`** (`IMP-0120`): fixture autouse de sessão bloqueando
   `socket.connect`/`connect_ex`/`create_connection` fora de loopback; marker `allow_network`
   (usado pelo smoke ao vivo do OpenRouter).
2. **`orchestrator/sysinit.py`** (`IMP-0121`): 7ª sonda `swarm_llm` read-only (provider, modelo,
   timeout, chave configurada como booleano) -- `WARN` quando falta chave HTTP, nunca `FAIL`.
3. **`system_one/repo_extractor.py` + `cli/commands/system_one.py`** (`IMP-0122`): janela de
   commits (`since`, `skip_merges`) no `_run_git_log`/`extract_from_git_history`/
   `export_repo_dataset` e flags `--since`/`--no-merges` no `dataset extract-repo`.
4. **`scripts/seal_holdout_v3.py` + `data/repo_splits/test_v3.jsonl` + `split_v3_manifest.json`**
   (`IMP-0122`): v3 selado só com commits pós-selo, grupos sensíveis excluídos, prova de
   disjunção por `source_group` e conteúdo contra v1/v2; guarda em `tests/test_split_v3_manifest.py`.
5. **`quality/wiring_auditor.py`** (`IMP-0123`): `DEFAULT_CLI_ONLY_ALLOWLIST` (vazia hoje) +
   detecção de entradas podres; o allowlist silencia o gate mas o módulo continua visível no report.

## 4. Evidência do holdout v3 (`IMP-0122`)

`70 linhas / 35 casos de risco respondíveis`, 35 commits de origem, SHA-256 `bb6b82eb...`.
Relatório completo em `ADR-062 §10`.

| Engine | Accuracy | CI95 | AUC | McNemar vs maioria |
|---|---|---|---|---|
| ONNX | **68.57%** (24/35) | [51.43%, 82.86%] | 0.8276 | `p=0.2668` (n.s.) |
| Majority | 82.86% (29/35) | [68.57%, 94.29%] | n/a | -- |
| Heuristic | 17.14% (6/35) | [5.71%, 31.43%] | 0.4655 | `p=0.0001` (contra) |

Selo de 70%: **não suportado** neste split. Decisão: nenhuma mudança de modelo/calibração/
threshold (governança exige aprovação); o resultado é a evidência de que o v2 estava otimista
por contaminação de seleção.

## 5. TDD (RED → GREEN)

`tests/test_sprint_c_ai_harness.py` (novo, 9 testes) + `tests/test_split_v3_manifest.py` (5) +
ajuste de `tests/test_sysinit.py` (6 → 7 sondas):

- RED confirmado: **5 failed / 2 passed** (rede, sonda sysinit, allowlist CLI) e depois
  **2 failed** (janela de commits + flags CLI).
- GREEN: **33 passed** no conjunto alvo (Sprint C + split v3 + sysinit + reachability).

## 6. Pre-Flight

| Gate | Resultado |
|---|---|
| `pytest` (conjunto alvo) | **33 passed** + `test_fixer.py` **9 passed** após o refactor do `C901` |
| `mypy .` | **0 erros** (211 arquivos) |
| `ruff check` + `format --check` | **0 erros** (405 arquivos) — `C901` de `_transform_function_args` corrigido por extração de helpers |
| Smoke tier | **726 passed** (`-n 2`, 132.09s) |
| Secret scan | **PASS** (0 segredos) |
| `audit --contracts` | **PASS** (apenas WARNs de drift pré-existentes) |
| `audit --structure` | **PASS** |
| `audit --wiring --strict` | **PASS** (wiring + strict test verification; `node` precisa estar no PATH do processo) |

## 7. Risco, Blast Radius & Rollback

- **Blast radius**: harness de testes (guarda global), sonda adicional do `/sysinit`, extração de
  dataset (parâmetros com default retrocompatível) e allowlist do reachability.
- **Rollback**: revert do PR; o v3 é um arquivo novo (nada consome o split por default).
- **Riscos**: a guarda de rede pode bloquear um teste legítimo → allowlist `allow_network` pontual;
  o v3 tem n pequeno e classe desbalanceada → reportado com CI, sem conclusão além do suportado.

## 8. Checklist

- [x] Itens aprovados pelo usuário
- [x] TDD RED -> GREEN (14 testes novos + ajuste de contagem do sysinit)
- [x] backlog + state.md + este documento
- [ ] Pre-Flight final (pre-push no push da branch)
