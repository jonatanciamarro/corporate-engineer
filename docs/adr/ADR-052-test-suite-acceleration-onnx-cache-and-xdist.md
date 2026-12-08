# ADR-052: Aceleração da Suíte Pytest sem Perda de Qualidade (`IMP-0063`)

- **Status**: Accepted / Implemented (`IMP-0063`)
- **Data**: 2026-12-06
- **Ticket / Melhoria**: `IMP-0063`
- **Autores**: Corp-Pipeline Master Orchestrator
- **Branch**: `feat/IMP-0060-test-suite-acceleration` (originalmente derivada de `main` `cc891bf`, sincronizada com `origin/main` `c66740b`)

---

## 1. Contexto & Problema (Evidência Empírica)

A suíte de testes local atingiu **`657.99s` (`~11 min`)** para `587` testes (`547.32s` em `IMP-0059`, `657.99s` em `IMP-0057`), degradando o loop de TDD e feedback pré-commit/pre-push.

Perfilamento direto em `2026-12-06` (`cProfile`, `pytest --durations=25`, micro-benchmarks isolados) provou que o gargalo **não** é excesso de cobertura, mas sim desperdício concentrado:
1. **`95.7%` de `AutonomousEngineeringGraph.run_pipeline()` (`29.650s` de `30.978s`) vai para ONNX DeBERTa em CPU**:
   - `ONNXNLIDecisionEngine._resolve_runtime()` recarrega `models/model_int8.onnx` (`172.3 MB`) e `models/tokenizer.json` (`8.6 MB`) do zero em cada nova instância (`3.80s–4.27s`), sem cache em processo.
   - `run_pipeline()` (`src/corporate_engineer/orchestrator/graph.py`) instancia `ProactiveAnticipator` dentro do loop de `REPROMPT` e invoca `anticipator.refiner.refine()` **duas vezes seguidas** para o mesmo prompt (`22.73s` em `detect_domain` quando não há keyword exata).
   - Testes de contrato FSM/Gates/CLI em `tmp_path` vazam para o modelo real no CWD via `_resolve_default_model_path()` quando `tmp_path/models/` não existe, executando dezenas de inferências DeBERTa apenas para validar transições de estado ou `SIMULATED_NO_EXECUTOR`.
2. **Descoberta de arquivos não podada (`rglob`) e gravação O(N²) de cache AST**:
   - `SemanticCodeEvaluator.evaluate_directory()` (`eval/scorecard.py`) e `BlastRadiusAnalyzer._discover_python_files()` (`rag/impact.py`) usam `root.rglob("*.py")` e filtram `.venv`/`.git` apenas após percorrer toda a árvore (`0.639s` vs `0.013s` com `os.walk` podando diretórios — **49× mais rápido**).
   - `CachedASTCodebaseIndexer.get_all_symbol_names()` regrava o JSON inteiro em disco a cada arquivo na carga fria sem escrita atômica (`os.replace`) e sem isolamento por worker `pytest-xdist`.
3. **Tiers descalibrados e execução serial 1-core**:
   - `tests/test_imp0031_mutation_sandbox.py` (`23.64s`, ~14 subprocessos `pytest` aninhados) e `test_eval_holdout_cli_and_mcp_tool` (`14.63s` de inferência ONNX em 20 casos) executam no tier `SMOKE`.
   - `pytest-xdist` não está instalado no ambiente (`4` CPUs locais ociosas).

---

## 2. Requisitos Alinhados (`grill-me_v2`)

1. **Equivalência Bit-Exact em Produção (Nível 1)**:
   - Nenhuma alteração na semântica viva de classificação/threshold do Sistema 1 (`ADR-048 §7` preservado): otimizações em `src/` devem produzir exatamente as mesmas decisões e payloads.
   - Zero mocks `autouse` globais desligando ONNX no `conftest.py`: canários reais (`test_sysinit_real_workspace_smoke`, `test_eval_holdout_cli_and_mcp_tool`, `test_system_one_benchmark_run_multiple_engines`, `test_hook_resilience_and_rule_triggers`) devem continuar exercitando o binário ONNX, handshake MCP stdio e sandbox de mutação reais.
2. **Arquitetura de Cache, Injeção & Paralelismo (Nível 2 & 3)**:
   - Cache em processo thread-safe (`threading.RLock`) para `(ort.InferenceSession, Tokenizer)` em `nli_engine.py`, chaveado por `(str(resolved_model_path), model_size, model_mtime_ns, str(resolved_tok_path), tok_size, tok_mtime_ns, id(ort_cls), id(tok_cls))` com kill-switch `CORP_DISABLE_ONNX_CACHE=1`.
   - Eliminação da chamada redundante `refiner.refine()` em `graph.py` e injeção opcional na borda (`router: SystemOneRouter | None = None`) em `ProactiveAnticipator` e `AutonomousEngineeringGraph`.
   - Poda de diretórios via `os.walk` em `scorecard.py` e `impact.py`; escrita atômica (`tempfile` + `os.replace`) e isolamento de cache por `PYTEST_XDIST_WORKER` em `CachedASTCodebaseIndexer` (com escrita em lote em `get_all_symbol_names()`).
   - Recalibração de `tests/suite_tiers.py` (incluindo `test_imp0031_mutation_sandbox.py` em `SLOW_TEST_FILES` e marcador `@pytest.mark.slow` pontual em `test_eval_holdout_cli_and_mcp_tool`) + `pytest-xdist>=3.6.0` opcional no extra `dev` sem hardcodar `-n auto` em `addopts` (evitando overhead em subprocessos unitários de mutação).
   - Meta de SLA: Smoke local **≤ 25s**; Full local **≤ 90–120s** (redução ≥ 5×).
3. **Segurança, Concorrência & Rollback (Nível 4 & 5)**:
   - Base Git: branch limpa `feat/IMP-0060-test-suite-acceleration` derivada de `main` (`cc891bf`, pós-merge `PR #60`).
   - Zero degradação de cobertura ou contratos `_FrozenDTO`; rollback imediato via `CORP_DISABLE_ONNX_CACHE=1` ou execução serial sem `-n`.

---

## 3. Decisão Arquitetural

Implementar a aceleração em 4 alavancas ortogonais (Degrau 0 determinístico):
1. **Runtime System-One & Orquestrador (`nli_engine.py`, `anticipator.py`, `graph.py`)**: cache `RLock` de sessão/tokenizer com chave composta e invalidação automática para mocks (`id(loader)`), helper público `clear_onnx_runtime_cache()` exportado em `system_one/__init__.py` e `__init__.py`, reuso do `RevisedPromptSpec` já calculado por `ProactiveAnticipator`, e injeção explícita de `router`.
2. **Descoberta AST & Cache Seguro (`scorecard.py`, `impact.py`, `cached_ast_indexer.py`)**: `os.walk` podado, escrita atômica por `os.replace` e sufixo `PYTEST_XDIST_WORKER` quando executado sob `xdist`.
3. **Tiers & Isolamento de Testes Estruturais (`tests/suite_tiers.py`, `tests/test_holdout.py`, testes FSM/Gate/Wiring)**: injeção explícita de `HeuristicDecisionEngine()` nos testes que validam apenas máquina de estados, flags CLI ou contratos de erro em `tmp_path` (preservando integrais os canários ONNX).
4. **Paralelismo Seguro (`pyproject.toml`, `quality/gate.py`, `quality/git_hooks_installer.py`, `.github/workflows/ci.yml`)**: `pytest-xdist>=3.6.0` no grupo `dev` e ativação consciente (`-n auto --dist loadgroup` quando `xdist` disponível na suíte principal, nunca em sub-sandboxes de 1 teste).

---

## 4. Alternativas Consideradas

| Opção | Motivo da Rejeição |
|---|---|
| `monkeypatch` `autouse=True` desligando ONNX no `conftest.py` | Mascararia regressões reais de carregamento de DLL (`msvc-runtime`), `tokenizer.json` e logits (`Test Theater`). |
| Fast-Guard léxico alterando `SystemOneRouter.route_agent()` agora | Mudaria a semântica viva de roteamento em produção sem eval comparativo prévio (`ADR-048 §7`). |
| Apenas adicionar `pytest-xdist` sem corrigir ONNX/CWD | 4 workers carregando DeBERTa 172 MB em paralelo competiriam por CPU/RAM mantendo suíte acima de ~200s e não acelerariam o runtime real. |

---

## 5. Consequências, Blast Radius & Rollback

- **Blast Radius** (`blast_radius` AST): `nli_engine.py` (15 arquivos / 27 símbolos downstream) e `graph.py` (33 arquivos / 42 símbolos downstream), além de `anticipator.py`, `scorecard.py`, `impact.py`, `cached_ast_indexer.py`, `gate.py`, `git_hooks_installer.py`, `pyproject.toml`, `ci.yml` e `tests/`.
- **Invariantes Protegidos**: `threading.RLock()` em todo estado compartilhado, escrita atômica em disco via `os.replace()`, isolamento de workers `xdist`, compatibilidade retroativa total de assinaturas públicas e conformidade estrita com `audit --wiring --strict`.
- **Rollback**: `CORP_DISABLE_ONNX_CACHE=1` desativa o cache em processo sem alteração de código; remoção de `-n auto` restaura execução serial; `git revert` reverte a PR inteira de forma atômica.
