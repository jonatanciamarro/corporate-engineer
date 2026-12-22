# PR-CORP-095 -- feat(sprint2): IMP-0086/0087/0100/0101 -- Confiabilidade do Harness

> **Branch**: `feat/IMP-0086-sprint2-harness-reliability`
> **Base**: `main` (`c0d57c5`, merge do [PR #125](https://github.com/jonatanciamarro/corporate-engineer/pull/125))
> **Ref**: `IMP-0086`, `IMP-0087`, `IMP-0100`, `IMP-0101` (Sprint 2)
> **Status**: `IMPLEMENTED`
> **Data**: `2026-12-22`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| IDs | `IMP-0086` + `IMP-0087` + `IMP-0100` + `IMP-0101` |
| Categoria | `QUALITY` / `RELIABILITY` / `AUTOMATION` |
| Sprint | 2 de 5 do programa aprovado pelo usuário em 2026-12-22 |
| Risco | `LOW` (diagnóstico, template de hook e descoberta best-effort) |

## 2. Problema / Limitação Atual

1. `audit --strict` mostrava apenas `Strict Test Verification FAIL` sem dizer qual teste quebrou.
2. O hook pre-push fixava `--workers auto`, impossível de ajustar em máquinas com pouca RAM.
3. Sem `.venv` e sem `python` no PATH, o `launch_mcp.mjs` falhava com `ENOENT`.
4. O bloqueio fail-closed do guard não dizia como reparar o ambiente.

## 3. Mudanças

1. **`cli/commands/quality.py`**: `_test_failure_excerpt` imprime, no modo texto, as linhas
   `FAILED`/`ERROR` do pytest (ou o último trecho do output) quando a verificação estrita falha.
2. **`quality/git_hooks_installer.py`**: pre-push gerado usa
   `--workers "${CORP_PREPUSH_WORKERS:-auto}"` (default preservado).
3. **`launch_mcp.mjs`**: resolução do interpretador em cadeia `.venv` -> `CORP_PYTHON_BIN` ->
   PATH (`py`/`python3`/`python`) -> locais conhecidos (uv, Python local, `~/.local/bin`) via
   glob mínimo sem dependência; qualquer falha mantém o fallback JSON estruturado.
4. **`pre_tool_security_guard.py`**: `_internal_error_reason` anexa a remediação exata
   (`uv python install 3.11.9` + `uv pip install -e ".[dev,onnx]"`) ao deny fail-closed.

## 4. TDD (RED → GREEN)

`tests/test_sprint2_harness_reliability.py` (novo, 4 testes):
- audit em texto exibe `FAILED tests/test_demo.py::test_red` e retorna 1;
- hook gerado contém `--workers "${CORP_PREPUSH_WORKERS:-auto}"`;
- launcher com `PATH` vazio resolve via `CORP_PYTHON_BIN` (fallback JSON = `sys.executable`);
- guard inclui a remediação no motivo e na decisão.

Vizinhos: `36 passed` (`test_imp0054`, `test_fallback_telemetry`, `test_proactive_pipeline`).

## 5. Pre-Flight

| Gate | Resultado |
|---|---|
| `pytest tests/test_sprint2_harness_reliability.py` | **4 passed** |
| `pytest` dos arquivos vizinhos | **36 passed** |
| `ruff check` (arquivos alterados) | **0 erros** |
| `node --check launch_mcp.mjs` | **OK** |
| Pre-push strict audit | executado no push desta branch |

## 6. Risco, Blast Radius & Rollback

- **Blast radius**: CLI de audit, template de hook, launcher JS e hook do guard.
- **Rollback**: revert do PR; cada item é independente.
- **Riscos**: descoberta de interpretador pode escolher um Python sem dependências do projeto
  em último caso -- o `.venv` continua primeiro e o fallback continua estruturado/visível.

## 7. Checklist

- [x] Itens aprovados pelo usuário
- [x] TDD RED -> GREEN (4 testes)
- [x] backlog + state.md + este documento
- [ ] Pre-Flight final (pre-push no push da branch)
