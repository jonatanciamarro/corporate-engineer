# PR-CORP-074 -- refactor(system_one): IMP-0073 -- Split ONNX runtime from NLI decision layer (ADR-061)

> **Branch**: `feat/IMP-0073-nli-runtime-split`
> **Base**: `main` (`3d9d812`, pós-merge `PR #91`)
> **ADR**: `docs/adr/ADR-061-god-file-decomposition-and-structural-budget.md`
> **Data**: `2026-12-12`
> **Pre-Flight**: `APPROVED (audit --strict PASS | 791 tests collected | Ruff 0 | Mypy 0 [181] | Secrets 0 | audit --wiring --strict PASS | reachability 68 modules 0 orphans)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0073` (metade `nli_engine.py`) |
| Categoria | `MAINTAINABILITY` / `ARCHITECTURE` |
| Título | Separação do runtime ONNX da camada de decisão do NLI |
| ADR | `ADR-061` |
| Branch | `feat/IMP-0073-nli-runtime-split` |
| Risco | `HIGH` (motor neural do Sistema 1) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Suíte completa (`audit --strict`) | PASS | `791` testes coletados, execução completa PASS |
| Ruff check / format | PASS | `All checks passed!` |
| Mypy | PASS | `0 issues` em `181` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Wiring / Reachability | PASS | strict PASS; `68` módulos, `0` órfãos, `0` CLI-only |

## 3. Resumo das Mudanças

1. **`system_one/nli_runtime.py` (novo, 515 LOC)**: `_ONNXRuntimeMixin` com sessão, tokenizer,
   cache ONNX, feed dict, encoding e scoring bruto (12 métodos) + helpers de módulo
   (`_create_onnx_session`, `_softmax`, `_sigmoid`, `_unwrap_logits`, `_resolve_default_model_path`,
   `clear_onnx_runtime_cache`, etc.).
2. **`system_one/nli_engine.py` (988 → 522 LOC)**: `ONNXNLIDecisionEngine(SystemOneEngine,
   _ONNXRuntimeMixin)` mantém apenas a camada de decisão (`decide_*`, `evaluate`, disponibilidade
   e fallback) e re-exporta a superfície histórica via `__all__` explícito.
3. **Zero duplicação**: os símbolos compartilhados são o mesmo objeto em ambos os módulos
   (coberto por teste de identidade).
4. **Ratchet ruff**: complexidade pré-existente de `_resolve_runtime`/`_build_batch_feed_dict`
   congelada em `per-file-ignores` do `nli_runtime.py` (nunca cresce).

## 4. TDD & Evidências

- `tests/test_nli_engine_decomposition.py` (3 testes RED→GREEN): superfície congelada por golden,
  os dois módulos ≤ 800 LOC, identidade dos símbolos compartilhados e herança do mixin.
- `52` testes de System-One/NLI verdes (`test_system_one`, cache ONNX, fallback/ONNX default,
  dual/repo extractor, colab ONNX).
- Red Team (`dialectic`): `VERIFIED` com execução da Chaos Matrix.

## 5. Riscos & Rollback

- **Riscos**: ciclo de import entre runtime e engine (evitado: runtime não importa o engine;
  helpers usados pelo mixin vivem no runtime) e perda de símbolo no re-export (golden).
- **Rollback**: `git revert` do PR restaura o `nli_engine.py` monolítico.

## 6. Checklist

- [x] Superfície histórica preservada (golden)
- [x] TDD RED→GREEN
- [x] Pre-Flight completo (`audit --strict`)
- [x] `audit --wiring --strict` + reachability
- [x] `state.md` e backlog atualizados
