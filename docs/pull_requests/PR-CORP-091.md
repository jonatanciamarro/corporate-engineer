# PR-CORP-091 -- fix(tests): IMP-0083 -- Golden do Pipeline Hermético ao Artefato ONNX Local

> **Branch**: `fix/IMP-0083-hermetic-pipeline-golden`
> **Base**: `main` (`5b3ed32`, merge do [PR #115](https://github.com/jonatanciamarro/corporate-engineer/pull/115))
> **Ref**: `IMP-0083`, contexto `ADR-062 §9` / [PR-CORP-080 §5.5](PR-CORP-080.md)
> **Status**: `IMPLEMENTED` (Gates auto-aprovados pelo usuário em 2026-12-14)
> **Data**: `2026-12-14`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0083` |
| Categoria | `QUALITY` / `RELIABILITY` |
| Título | Golden de caracterização do pipeline hermético ao ambiente (artefato ONNX gitignored) |
| Branch | `fix/IMP-0083-hermetic-pipeline-golden` |
| Risco | `LOW` (somente teste) |

Fase 0 executada antes da implementação (`refiner -> contexto -> o-que-voce-faria
D3/CONFIRM -> mentor`, `PhaseContractAuditor` **PASS**). Gates auto-aprovados.

## 2. Problema / Limitação Atual

`test_golden_dry_run_pipeline_snapshot` falhava em todo pre-flight local deste
workspace: o `ProactiveAnticipator` constrói `SystemOneRouter(workspace_root=...)`,
que usa o **ONNX NLI** quando `models/model_int8.onnx` existe (gitignored, presente
localmente, ausente no CI) e a heurística caso contrário. A detecção semântica de
domínio escolhe `sysinit` no ONNX e `skills` na heurística, então o snapshot
esperado (`test_files`) alternava por ambiente. O [PR-CORP-080 §5.5](PR-CORP-080.md)
registrou a não-hermeticidade, mas atribuiu o valor a um "resíduo de máquina" --
a causa real é essa bifurcação ONNX/heurística.

## 3. Mudanças

1. **`tests/test_graph_decomposition.py`**: novo helper `_force_heuristic_router`
   que fixa `corporate_engineer.orchestrator.anticipator.SystemOneRouter` no
   `HeuristicDecisionEngine` determinístico (mesmo padrão dos testes estruturais,
   `ADR-052`), aplicado no teste do golden.
2. **Golden commitado inalterado**: a heurística já produz o valor persistido
   (`skills`); nenhuma regeneração foi necessária.
3. **Governança**: `IMP-0083` no backlog, `state.md`, este documento.

## 4. Evidência (A/B)

| Condição | Resultado |
|---|---|
| Com `models/model_int8.onnx` (antes: FAIL) | **4 passed** (`tests/test_graph_decomposition.py`) |
| Sem o artefato, renomeado temporariamente e restaurado (condição do CI) | **4 passed** |

Nenhum código de produção foi alterado.

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| Smoke serial `-m "not slow"` | **673 passed, 0 failed** (primeiro smoke integralmente verde neste workspace), 223 deselected, 139.16 s |
| `ruff check .` / `ruff format --check .` | **0 erros** / 374 arquivos formatados |
| `mypy .` | **0 erros** (197 arquivos) |
| `audit --wiring` / `--structure` / `--contracts` | **PASS** / **PASS** / **PASS** |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: apenas o teste do golden.
- **Rollback**: revert trivial.
- **Limite**: o golden continua caracterizando o caminho heurístico; o caminho ONNX é coberto pelas suítes dedicadas do Sistema 1 (holdout/benchmark), não por este snapshot.

## 7. Checklist

- [x] Fase 0 na ordem (contratos PASS); Gates auto-aprovados
- [x] A/B provado com e sem o artefato
- [x] state.md + backlog + este documento
- [x] Pre-Flight final (smoke serial 673 passed, zero falhas; Ruff 0; Mypy 0 [197]; Wiring/Structure/Contracts PASS)
