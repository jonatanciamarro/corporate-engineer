# PR-CORP-059 -- perf(tests,system_one,orchestrator,rag): IMP-0063 -- Aceleração da Suíte Pytest sem Perda de Qualidade (ADR-052)

> **Branch**: `feat/IMP-0060-test-suite-acceleration`
> **Base**: `main` (`c66740b`, sincronizada pós-merge `PR #65`)
> **ADR**: `docs/adr/ADR-052-test-suite-acceleration-onnx-cache-and-xdist.md`
> **Data**: `2026-12-08`
> **Pre-Flight**: `APPROVED (Full 644/644 PASS em 201.27s c/ 87% cov vs 657.99s baseline | Smoke 424/424 PASS em 30.17s [44.88s cold] vs 103.63s | Ruff 0 [268] | Mypy Win/Linux 0 [146 / 75] | Secrets 0 | Wiring 62/62 + Reachability 48/48 PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0063` (branch `feat/IMP-0060-test-suite-acceleration`) |
| Categoria | `EFFICIENCY` / `OPTIMIZATION` / `RELIABILITY` |
| Título | Aceleração da Suíte Pytest (Cache ONNX `RLock`, Single-Pass `refine()`, `os.walk` Podado, AST Cache Atômico & `pytest-xdist`) |
| ADR | `ADR-052` |
| Branch | `feat/IMP-0060-test-suite-acceleration` |

## 2. Pre-Flight Final & Benchmark Comparativo

| Check / Tier | Baseline | Pós-`IMP-0063` (Pós-Merge `c66740b`) | Detalhe |
|---|---|---|---|
| Full suite (`-n auto --dist loadgroup --cov=src`) | `657.99s` (`587` testes, sem cov) | **`201.27s`** (`644/644`, **`87%` cov**) | **~3.27× mais rápido** com `+57` testes e cálculo de cobertura (`10044` stmts) |
| Smoke tier (`-m "not slow"`) | `102.60s` (`379`) / `103.63s` (`405/407`) | **`30.17s`–`44.88s`** (`424/424 PASS`, `-n auto`) | **Up to ~3.4× mais rápido** cobrindo todos os `424` testes `not slow` |
| Ruff check / format | `0` (`256`) | **PASS** (`0`, `268` arquivos) | `All checks passed!` / `268 files already formatted` |
| Mypy | `0` (`141` / `74`) | **PASS** (`0`, `146` Win / `75` `src/` Linux) | Zero erros estáticos Windows e Linux |
| Secret Scanner | `0` | **PASS** (`0 secrets`) | `secret_scanner.py .` + `CanonicalSecretScanner` |
| Wiring / Reachability | `61/61` + `47/47` | **PASS** (`62/62` + `48/48`) | `25 LIVE_HOOK + 15 LIVE_MCP + 8 OFFLINE_TOOL`, zero órfãos |

## 3. Resumo das Mudanças

1. **Runtime System-One (`system_one/nli_engine.py`, `system_one/__init__.py`, `__init__.py`)**:
   - Cache global protegido por `threading.RLock()` (`_ONNX_RUNTIME_CACHE`) para `(InferenceSession, Tokenizer)` apenas quando carregados do disco (`self._session is None and self._tokenizer is None`), chaveado por caminhos resolvidos, `(st_size, st_mtime_ns)` e referências fortes `(ort_cls, tok_cls)` contra reuso de `id()` após GC em mocks `sys.modules`.
   - Kill-switch `CORP_DISABLE_ONNX_CACHE` (`1`/`true`/`yes`), API pública `clear_onnx_runtime_cache()` exportada em `system_one/__init__.py` e `__init__.py`, e limite automático `intra_op_num_threads=1` / `inter_op_num_threads=1` sob `PYTEST_XDIST_WORKER` via `_create_onnx_session()` para eliminar contenção multi-thread em workers `xdist`.
2. **Orquestrador Single-Pass (`orchestrator/anticipator.py`, `orchestrator/graph.py`)**:
   - `ProactiveAnticipator(..., router=None)` e `anticipate_with_spec()` puro evitando a chamada duplicada de `refiner.refine()` em `AutonomousEngineeringGraph.run_pipeline()`.
   - Injeção opcional `router` salva em `self._router` em `AutonomousEngineeringGraph.__init__` (preservando `@property def router` de `ExecutionGraph`) e propagada ao `ProactiveAnticipator` (instanciado antes do `while True`) e `ASTSelfHealingFixer`.
3. **Descoberta AST Podada & Concorrência (`eval/scorecard.py`, `eval/fixer.py`, `eval/holdout.py`, `rag/impact.py`, `rag/cached_ast_indexer.py`)**:
   - Substituição de `rglob("*.py")` por `os.walk` ordenado podando `dirs[:]` (`.venv`, `.git`, `node_modules`, `__pycache__`, etc.).
   - `CachedASTCodebaseIndexer`: `threading.RLock`, isolamento por `PYTEST_XDIST_WORKER` sanitizado, escrita atômica via `NamedTemporaryFile` + `os.replace()` e persistência em lote (`save=False` + flush único) em `get_all_symbol_names()` e `BlastRadiusAnalyzer`.
   - `persist_eval_report()` com sufixo `{pid}_{uuid6}` para evitar colisões dentro do mesmo segundo.
4. **Tiers, `pytest-xdist` & Canários Reais Preservados**:
   - `pytest-xdist>=3.6.0` no grupo `dev` (`pyproject.toml`); `QualityGateRunner.run_tests(..., workers=None)` e CLI `audit --workers` + `pre-push` (`--workers auto`) + CI (`-n auto --dist loadgroup`), mantendo `ASTMutationEngine` isolado de `-n` e `tests/conftest.py` atômico.
   - `tests/suite_tiers.py` inclui `test_imp0031_mutation_sandbox.py` e marcações pontuais `@pytest.mark.slow` em `test_eval_holdout_cli_and_mcp_tool` (`test_holdout.py`) e `test_handle_eval_holdout_runs_on_frozen_split` (`test_evaluation.py`).
   - Injeção explícita de `SystemOneRouter(engine=HeuristicDecisionEngine())` apenas em testes puramente estruturais/FSM/concorrência/wiring, preservando 100% intactos todos os canários reais de ONNX, CLI padrão, MCP e Mutação (`tests/test_suite_acceleration_and_onnx_cache.py`: 8 testes Shift-Left TDD incluindo `CHAOS-001`).
