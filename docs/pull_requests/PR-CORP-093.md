# PR-CORP-093 -- test(quality): IMP-0085 -- Teste CHAOS do launcher hermético ao PATH

> **Branch**: `fix/IMP-0085-path-hermetic-launcher-chaos`
> **Base**: `main` (`4b9269a`, merge do [PR #121](https://github.com/jonatanciamarro/corporate-engineer/pull/121))
> **Ref**: `IMP-0085`
> **Status**: `IMPLEMENTED`
> **Data**: `2026-12-22`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0085` |
| Categoria | `QUALITY` / `RELIABILITY` |
| Título | Teste CHAOS do launcher não deve depender do `python` do PATH ambiente |
| Branch | `fix/IMP-0085-path-hermetic-launcher-chaos` |
| Risco | `LOW` (só o ambiente do subprocesso de teste fica controlado) |

## 2. Problema / Limitação Atual

`tests/test_fallback_telemetry_and_onnx_default.py::test_mcp_wrapper_launch_mcp_mjs_and_hooks_json_prioritize_venv`
copia o `launch_mcp.mjs` para um diretório temporário sem `.venv` e exercita o
fallback estruturado do launcher. O subprocesso herdava o `PATH` ambiente: em
máquinas sem `python` no `PATH` (caso deste sandbox Windows) o `spawnSync python`
falha com `ENOENT` e o pre-push strict audit reprova por fator de ambiente, não
por regressão de código. Evidência de 2026-12-21/22: o push só passou com
`.venv\Scripts` injetado no `PATH`; o teste isolado passa (`1 passed`) com o
`PATH` corrigido.

## 3. Mudanças

1. **`tests/test_fallback_telemetry_and_onnx_default.py`**: o subprocesso de
   CHAOS recebe `env` com `PATH` hermético -- o diretório de `sys.executable`
   (o interpretador que roda a suíte) entra na frente do `PATH` ambiente, então
   o fallback `python` sempre resolve, em qualquer máquina. Mesmo padrão do
   `IMP-0083` (golden hermético ao ambiente).
2. **Governança**: `IMP-0085` no backlog, `state.md`, este documento.

## 4. TDD (RED → GREEN)

- **RED**: pre-push de 2026-12-21 reprovado com
  `Chaos launch_mcp.mjs failed: ... spawnSync python ENOENT` (sem `python` no PATH).
- **GREEN (A/B)**: o mesmo teste passa `1 passed` **com e sem** `.venv\Scripts`
  no `PATH` ambiente (6.24 s / 4.45 s); arquivo completo **8 passed**.

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| `pytest tests/test_fallback_telemetry_and_onnx_default.py` | **8 passed** |
| `ruff check` / `ruff format --check` (arquivo) | **0 erros** / formatado |
| `mypy` (arquivo) | **0 erros** |
| Pre-push strict audit (`audit --strict --test-marker "not slow" --workers 4`) | executado no push desta branch |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: um único arquivo de teste; nenhuma mudança em `src/`.
- **Rollback**: revert do PR restaura a herança do `PATH` ambiente.
- **Riscos**: mínimo -- o CHAOS continua exercitando o fallback do launcher; apenas o interpretador de fallback fica determinístico.

## 7. Checklist

- [x] Aprovação do usuário para implementar (`SAVED_NOT_APPROVED` → `IMPLEMENTED`)
- [x] TDD RED -> GREEN com A/B de `PATH`
- [x] state.md + backlog + este documento
- [x] Pre-Flight final (pre-push strict audit PASS no push da branch; CI 3/3 verde no [PR #122](https://github.com/jonatanciamarro/corporate-engineer/pull/122))
