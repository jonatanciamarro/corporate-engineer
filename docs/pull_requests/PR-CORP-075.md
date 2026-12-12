# PR-CORP-075 -- feat(eval): IMP-0074 -- Rigor estatístico do holdout do Sistema 1 (ADR-062)

> **Branch**: `feat/IMP-0074-s1-statistical-rigor`
> **Base**: `main` (`ed1fd51`, pós-merge `PR #93`)
> **ADR**: `docs/adr/ADR-062-statistical-rigor-system-one-holdout.md`
> **Data**: `2026-12-12`
> **Pre-Flight**: `APPROVED (audit --strict PASS | 798 tests collected | Ruff 0 [336 files formatted] | Mypy 0 [182] | Secrets 0 | audit --wiring --strict PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0074` |
| Categoria | `QUALITY` / `EVALUATION` |
| Título | Rigor estatístico do holdout do Sistema 1 (bootstrap CI, McNemar exato, `SealVerdict`) |
| ADR | `ADR-062` |
| Branch | `feat/IMP-0074-s1-statistical-rigor` |
| Risco | `MEDIUM` (harness de avaliação; sem mudança de modelo/threshold/split) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Suíte completa (`audit --strict`) | PASS | `798` testes coletados, execução completa PASS |
| Ruff check / format | PASS | `All checks passed!` / `336 files already formatted` |
| Mypy | PASS | `0 issues` em `182` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Wiring / Reachability | PASS | strict PASS |

## 3. Resumo das Mudanças

1. **DTOs aditivos (`models/eval.py`)**: `PairedComparison` (McNemar) e `SealVerdict`
   (`claimed` × `statistically_supported`); `EngineEvalStats.accuracy_ci_low/high`;
   `EvalReport.comparisons/seal`. Todos com default -- retrocompatíveis.
2. **Harness (`eval/holdout.py`)**: `_bootstrap_accuracy_ci` (percentil 95%, seed fixa,
   stdlib), `_mcnemar_exact` (binomial exato bilateral via `math.comb`), `_paired_comparisons`
   (cada engine contra `majority_baseline`) e `_seal_verdict` (critério conservador
   `ci_low > target`).
3. **CLI (`eval-holdout`)**: linha de cada engine ganha o `ci95` e são impressos os testes
   pareados e o veredito do selo.
4. **Registro corrigido**: `state.md` item 12 atualizado com os números reais de 2026-12-12
   (o `42.5%` era pré-`ADR-048`).

## 4. Evidências reais no split congelado (`test.jsonl`, SHA-256 `9ba2f06c...`)

| Engine | Accuracy | CI95 | ECE |
|---|---|---|---|
| ONNX | 85.0% (17/20) | [70%, 100%] | 0.148 |
| Majority | 60.0% (12/20) | -- | 0.400 |
| Heuristic | 40.0% (8/20) | -- | 0.460 |

McNemar ONNX × maioria: `p=0.179` (**não significativo**); selo de 70%: `claimed=True`,
`statistically_supported=False`. A conclusão honesta é que n=20 não permite afirmar
superioridade estatística.

## 5. TDD

- `tests/test_s1_statistical_rigor.py` (7 testes RED→GREEN): determinismo do bootstrap,
  casos-limite, McNemar contra a tabela binomial (`158/4096`), significância pareada,
  honestidade do `SealVerdict`, defaults retrocompatíveis e integração no
  `run_default_evaluation` (tmp split).
- Red Team (`dialectic`): `VERIFIED` com execução da Chaos Matrix.

## 6. Riscos & Rollback

- **Riscos**: bootstrap sensível a seed/iterações (fixados e testados); n=20 continua pequeno
  (o veredito reporta isso).
- **Rollback**: campos novos têm default e não alteram o comportamento existente;
  `git revert` simples.

## 7. Checklist

- [x] Golden da superfície de `models` atualizado deliberadamente (2 classes novas)
- [x] TDD RED→GREEN
- [x] Pre-Flight completo (`audit --strict`)
- [x] `state.md` e backlog atualizados
