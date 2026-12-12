# PR-CORP-076 -- feat(eval): IMP-0075 -- Split v2 selado do holdout do Sistema 1 (ADR-062 §8)

> **Branch**: `feat/IMP-0075-split-v2`
> **Base**: `main` (`5eaa98b`, pós-merge `PR #95`)
> **ADR**: `docs/adr/ADR-062-statistical-rigor-system-one-holdout.md` (§8)
> **Data**: `2026-12-12`
> **Pre-Flight**: `APPROVED (audit --strict PASS | 803 tests collected | Ruff 0 | Mypy 0 [182] | Secrets 0 | audit --wiring --strict PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0075` |
| Categoria | `QUALITY` / `EVALUATION` |
| Título | Split v2 selado do holdout do Sistema 1 (corpus maior com caveat de contaminação) |
| ADR | `ADR-062 §8` |
| Branch | `feat/IMP-0075-split-v2` |
| Risco | `MEDIUM` (dados de avaliação; sem mudança de modelo/threshold) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Suíte completa (`audit --strict`) | PASS | `803` testes coletados, execução completa PASS |
| Ruff check / format | PASS | `All checks passed!` |
| Mypy | PASS | `0 issues` em `182` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Wiring / Reachability | PASS | strict PASS |

## 3. Resumo das Mudanças

1. **`data/repo_splits/test_v2.jsonl` (novo)**: `val.jsonl` + `test.jsonl` deduplicados e
   ordenados deterministicamente -- **84 casos, 41 respondíveis**.
2. **`data/repo_splits/split_v2_manifest.json` (novo)**: selo com SHA-256 do corpus
   (`07c8d482...`), hashes e contagens das fontes, `v1_frozen_sha256` e o caveat de
   contaminação (`val` pode ter informado seleção/calibração -- `ADR-048`).
3. **`tests/test_split_v2_manifest.py` (novo, 5 testes)**: corpus idêntico ao selo, v1
   intocado (`9ba2f06c...`), v2 ⊇ v1, caveat declarado e harness rodando no v2 com
   baseline de maioria.
4. **`ADR-062 §8`**: decisão e medição registradas.

## 4. Evidências (v2, n=41 respondíveis)

| Engine | Accuracy | CI95 | ECE |
|---|---|---|---|
| ONNX | **90.24%** (37/41) | [80%, 98%] | 0.076 |
| Majority | 51.22% (21/41) | [37%, 66%] | 0.488 |
| Heuristic | 51.22% (21/41) | [37%, 66%] | 0.372 |

McNemar ONNX × maioria: `b=17 c=1 p=0.0001` (**significativo**); selo de 70%:
`claimed=True`, `statistically_supported=True`. No v1 (n=20) o mesmo teste dava
`p=0.179`: a diferença era poder estatístico.

## 5. Riscos & Rollback

- **Riscos**: otimismo por contaminação de `val` -- declarado no manifest e no ADR; o v1
  continua sendo o holdout comparável.
- **Rollback**: remover os arquivos novos (nenhum código de produção alterado).

## 6. Checklist

- [x] v1 intocado e verificado por SHA
- [x] v2 selado (SHA + contagem) e guardado por teste
- [x] Caveat de contaminação explícito
- [x] Pre-Flight completo (`audit --strict`)
- [x] `state.md` e backlog atualizados
