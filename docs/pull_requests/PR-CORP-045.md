# PR-CORP-045 -- fix(plugin,tests,governance): IMP-0044 -- Fallback de resolução `python` e injeção de `.venv` no `PATH` em `launch_mcp.py` + sync pós-PR #42

> **Branch**: `fix/IMP-0044-mcp-python-path-fallback`
> **Base**: `main` (`94b4525`)
> **Data**: 2026-11-29
> **Pre-Flight**: APPROVED (446/446 PASS)

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0044` (+ sincronização pós-merge `PR #42` / `IMP-0043`) |
| Categoria | `RELIABILITY` / `GOVERNANCE` |
| Título | Fallback de resolução `python` (`py` / `sys.executable`) & injeção de `.venv` no `PATH` em `launch_mcp.py` |
| Branch | `fix/IMP-0044-mcp-python-path-fallback` |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Pytest | PASS | `446 passed in 66.34s` via `.venv\Scripts\pytest -q` direto (`EXIT=0`) |
| Ruff check | PASS | `All checks passed!` (`EXIT=0`) |
| Ruff format | PASS | `193 files already formatted` (`EXIT=0`) |
| Mypy | PASS | `0 issues found in 109 source files` (`EXIT=0`) |
| Secret Scanner | PASS | `0 segredos detectados` (`EXIT=0`) |
| CLI Wiring Audit | PASS | `Capability Auto-Wiring PASS` (`EXIT=0`) |

## 3. Resumo das Mudanças

- **MCP Launcher (`.agents/plugins/corporate-engineer/launch_mcp.py`)**:
  - Extraída `build_child_env(repo_root, target_python, base_env=None)` garantindo que `target_python.parent` (`.venv/Scripts` ou `.venv/bin`) seja prependido ao `PATH` dos subprocessos do servidor MCP, mantendo `PYTHONPATH` e `PYTHONUNBUFFERED=1`.
- **Plugin Tests (`tests/test_mcp_server_and_plugin.py`)**:
  - Extraído `_resolve_mcp_command(cmd)` com fallback determinístico para `py` (no Windows) e `sys.executable` quando `python` não está no `PATH` global.
  - Adicionados 2 testes Shift-Left TDD (`test_resolve_mcp_command_fallback_without_python_on_path` e `test_launch_mcp_injects_venv_bin_into_child_path`).
- **Governança Pós-PR #42 (`state.md`, `.agents/orchestration/improvement-backlog.md`)**:
  - Promovido `IMP-0043` para `VERIFIED` (`PR #42` em `94b4525`) e registrado `IMP-0044` como `IMPLEMENTED`.

## 4. Evidência Shift-Left TDD

- **RED**: `.venv\Scripts\pytest tests/test_mcp_server_and_plugin.py -q` -> `3 failed, 14 passed` (`test_workspace_plugin_logo_and_plugin_root_cwd_resolution`, `test_resolve_mcp_command_fallback_without_python_on_path`, `test_launch_mcp_injects_venv_bin_into_child_path`).
- **GREEN**: `.venv\Scripts\pytest tests/test_mcp_server_and_plugin.py -q` -> `17 passed in 4.09s`; suíte completa `.venv\Scripts\pytest -q` -> `446 passed in 66.34s`.
