# PR-CORP-050 -- feat(system_one,models,cli,prompt): IMP-0049 -- Sistema 1 Dual (Cross-Encoder NLI + CausalLM Target-Token Scoring) & Extrator de Dataset Real Anti-Leakage (ADR-042)

> **Branch**: `feat/IMP-0049-system-one-dual-nli-and-repo-dataset`
> **Base**: `feat/IMP-0048-environment-doctor-auto-remediation` (`ff39e4e`) / `main` (`421b563`)
> **ADR**: `docs/adr/ADR-042-system-one-dual-onnx-nli-and-real-repo-dataset.md`
> **Data**: `2026-12-01`
> **Pre-Flight**: `APPROVED (487/487 PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0049` (com registro `IMP-0050` e `IMP-0051` no backlog) |
| Categoria | `EFFICIENCY` / `ARCHITECTURE` / `QUALITY` |
| Título | Sistema 1 Dual (`Cross-Encoder NLI` + `CausalLM` Target-Token Scoring) & Extrator de Dataset Real Anti-Leakage |
| ADR | `ADR-042` |
| Branch | `feat/IMP-0049-system-one-dual-nli-and-repo-dataset` |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Pytest | PASS | `487 passed in 208.89s` (`.venv\Scripts\pytest -q`) -- `EXIT=0` |
| Ruff check | PASS | `All checks passed!` -- `EXIT=0` |
| Ruff format | PASS | `214 files already formatted` -- `EXIT=0` |
| Mypy | PASS | `0 issues` (`119 source files`) -- `EXIT=0` |
| Secret Scanner | PASS | `0 secrets` -- `EXIT=0` |
| CLI Wiring Audit | PASS | `53/53` módulos conectados (`0` órfãos) -- `EXIT=0` |

## 3. Resumo das Mudanças

- **Motor ONNX Dual (`src/corporate_engineer/system_one/nli_engine.py`)**:
  - Leitura thread-safe de `id2label` a partir do `config.json` adjacente ao `.onnx` para indexar corretamente `entailment` e `contradiction`.
  - Suporte opcional `allow_causal_lm_scoring: bool = False` (preservando por padrão o guarda `ADR-041` contra logits não calibrados) para pontuar exclusivamente `token_id`s de tokens-alvo via `softmax` quando explicitamente habilitado.
- **Trainer Dual (`src/corporate_engineer/system_one/trainer.py`)**:
  - `training_mode` (`auto` | `nli` | `causal_lm`): padrão `nli` (`cross-encoder/nli-deberta-v3-small`, `AutoModelForSequenceClassification` + `ORTModelForSequenceClassification` Int8), preservando compatibilidade retroativa para `Qwen/Qwen2.5-0.5B-Instruct` (`SFTTrainer` + `ORTModelForCausalLM`).
- **Extrator de Dataset Real Anti-Leakage (`src/corporate_engineer/system_one/repo_extractor.py`, `models.py`)**:
  - `RepoDatasetExtractor` colhe `git log --numstat`, `docs/adr/ADR-*.md` e `.agents/orchestration/improvement-backlog.md` com `shell=False`, `timeout=15.0s`, tratamento de `dubious ownership`, confinamento estrito de caminho, sanitização via `CanonicalSecretScanner`, deduplicação SHA-256, split agrupado por `source_group` (`train`/`val`/`test`) contra vazamento e síntese de pares NLI.
  - Novos contratos `_FrozenDTO`: `RepoDatasetSourceStats` e `RepoExtractionReport`.
- **Auto-Wiring & Backlog (`__init__.py`, `system_one/__init__.py`, `cli/commands/system_one.py`, `prompt/refiner.py`, `.agents/orchestration/improvement-backlog.md`)**:
  - Subcomando `dataset extract-repo`, flags `--training-mode` e `decide --allow-causal-lm`, mapeamento no `ContextAwarePromptRefiner` e registro das Ondas 2 (`IMP-0050`) e 3 (`IMP-0051`) como `SAVED_NOT_APPROVED`.

## 4. Evidência Shift-Left TDD & Chaos Matrix

- **RED**: `tests/test_system_one_dual_and_repo_extractor.py` falhou na coleta antes da implementação (`ImportError` de `RepoExtractionReport` / `RepoDatasetExtractor`).
- **GREEN**: `484/484 PASS` na suíte completa (incluindo `CHAOS-001`..`CHAOS-004`) e `53/53` módulos wired no `CapabilityWiringAuditor`.
