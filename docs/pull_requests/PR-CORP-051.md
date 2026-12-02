# PR-CORP-051 -- perf(system_one,cli): IMP-0049 Follow-Up -- NLI Pair Alignment, Batch ONNX Scoring, Repo Splits & Colab Export Fallback (ADR-042)

> **Branch**: `perf/IMP-0049-nli-alignment-and-batching`
> **Base**: `main` (`a168335`, pós-merge `PR #48`)
> **ADR**: `docs/adr/ADR-042-system-one-dual-onnx-nli-and-real-repo-dataset.md`
> **Data**: `2026-12-02`
> **Pre-Flight**: `APPROVED (487/487 PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0049` (Follow-Up pós-`PR #48`, preparando entrada da Onda 2 `IMP-0050`) |
| Categoria | `EFFICIENCY` / `QUALITY` / `RELIABILITY` |
| Título | Alinhamento de Pares NLI ao `SystemOneRouter`, Inferência em Batch ONNX, Splits Reais & Fallback Colab `torch.onnx.export` |
| ADR | `ADR-042` |
| Branch | `perf/IMP-0049-nli-alignment-and-batching` |

## 2. Pre-Flight Final & Benchmark Holdout

| Check | Resultado | Detalhe |
|---|---|---|
| Pytest | PASS | `487 passed in 208.89s` (`.venv\Scripts\pytest -q`) -- `EXIT=0` |
| Ruff check | PASS | `All checks passed!` -- `EXIT=0` |
| Ruff format | PASS | `214 files already formatted` -- `EXIT=0` |
| Mypy | PASS | `0 issues` (`119 source files`) -- `EXIT=0` |
| Secret Scanner | PASS | `0 secrets` -- `EXIT=0` |
| CLI Wiring Audit | PASS | `53/53` módulos conectados (`0` órfãos) -- `EXIT=0` |
| Benchmark Holdout (`data/repo_splits/test.jsonl`, 40 amostras) | **70.0% (`onnx`) vs 42.5% (`heuristic`)** | Salto de `+40pp` (`30.0% -> 70.0%`) após retreino NLI alinhado (`model_int8.onnx` local) |

## 3. Resumo das Mudanças (Delta sobre `origin/main` `a168335` / `PR #48`)

- **Alinhamento de Hipóteses & Multi-Negative Sampling (`src/corporate_engineer/system_one/repo_extractor.py`, `data/repo_splits/*.jsonl`)**:
  - `RepoDatasetExtractor.to_nli_pairs()` alinhado às hipóteses exatas emitidas pelo `SystemOneRouter` (`CANONICAL_AGENTS`, `COMMIT_TYPES` e `assess_risk`) com `3` negativos rotacionados por amostra de classificação.
  - Extraídos e versionados os splits reais anti-leakage do repositório (`370` amostras: `train: 286`, `val: 44`, `test: 40`, `0` segredos).
- **Inferência ONNX em Batch & Isolamento de Sessão Injetada (`src/corporate_engineer/system_one/nli_engine.py`)**:
  - `_build_batch_feed_dict()` e `_score_pairs_batch()` avaliam múltiplas hipóteses de `decide_choice`/`decide_score` em uma única chamada `session.run()` com padding uniforme e fallback seguro para mocks batch=1.
  - Flag `_allow_disk_config` impede que sessões mock injetadas sem `model_path` leiam `models/config.json` do disco.
- **CLI & Receita Colab NLI Blindada (`src/corporate_engineer/cli/commands/system_one.py`, `src/corporate_engineer/system_one/trainer.py`, `scripts/train_system_one_nli_colab.py`)**:
  - `dataset recipe --training-mode nli` grava por padrão em `scripts/train_system_one_nli_colab.py` (evitando sobrescrever `scripts/train_system_one_colab.py`).
  - Receita NLI atualizada para `num_train_epochs=5`, compatibilidade `transformers` 4.x/5.x (`processing_class` vs `tokenizer`) e fallback automático para `torch.onnx.export` + `quantize_dynamic` caso `optimum` falhe no Colab.
- **Testes Determinísticos & Backlog (`tests/test_system_one_*.py`, `.agents/orchestration/improvement-backlog.md`, `state.md`)**:
  - Novos testes Shift-Left TDD para batching ONNX, alinhamento de hipóteses, fallback `torch.onnx.export` e isolamento de testes quando `models/model_int8.onnx` existe em disco; promoção de `IMP-0048` (`PR #47`) e `IMP-0049` (`PR #48`) para `VERIFIED`.
