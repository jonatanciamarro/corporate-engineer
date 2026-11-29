# PR-CORP-043 -- fix(plugin,governance): fix MCP pluginRoot cwd launcher, add logo, and sync post-merge governance (IMP-0042)

> **Branch**: `fix/IMP-0042-plugin-mcp-cwd-and-governance`
> **Base**: `main`
> **ADR**: `ADR-036-runtime-alignment-mcp-server-and-cli-honesty.md`
> **Data**: 2026-11-29

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0042` (Pós-Merge Hardening) |
| Categoria | `INTEGRATION` / `GOVERNANCE` |
| Título | Correção de `cwd = pluginRoot` no plugin MCP, inclusão de logo e atualização de governança pós-merge |
| Branch | `fix/IMP-0042-plugin-mcp-cwd-and-governance` |

## 2. Resumo Executivo

- **Correção do Plugin MCP (`.agents/plugins/corporate-engineer/`)**:
  - Criado [launch_mcp.py](.agents/plugins/corporate-engineer/launch_mcp.py) e atualizado [mcp_config.json](.agents/plugins/corporate-engineer/mcp_config.json) para usar `"command": "python"` com `"args": ["launch_mcp.py", "-m", "corporate_engineer.cli", "mcp", "serve", "--workspace", "../../.."]`, resolvendo corretamente a partir do `cwd` configurado pelo Antigravity (`pluginRoot`) e delegando para `.venv` com `PYTHONPATH` em `src/`.
  - Adicionado [logo.svg](.agents/plugins/corporate-engineer/assets/logo.svg) e `"logo": "assets/logo.svg"` em [plugin.json](.agents/plugins/corporate-engineer/plugin.json), zerando avisos no `agy plugin validate --strict`.
- **Shift-Left TDD (`tests/test_mcp_server_and_plugin.py`)**:
  - Adicionado `test_workspace_plugin_logo_and_plugin_root_cwd_resolution` validando o logo e executando o servidor MCP via subprocesso real a partir de `cwd = PLUGIN_DIR`.
- **Governança Pós-Merge**:
  - Atualizado [state.md](state.md) (`Branch Ativa: main` pós-PR #40, métricas `437/437 PASS`, itens concluídos e limpeza de branches/worktrees).
  - Promovidos os itens `IMP-0001`–`IMP-0042` para `VERIFIED` em [improvement-backlog.md](.agents/orchestration/improvement-backlog.md).

## 3. Evidência TDD & Pre-Flight

- **RED**: `test_workspace_plugin_logo_and_plugin_root_cwd_resolution` falhou antes da inclusão de `logo` e correção de `mcp_config.json`.
- **GREEN**: `437 passed` (`pytest -q`), `0` erros no `ruff check .`, `ruff format --check .`, `mypy .`, `secret_scanner.py` e `audit --wiring`.
- **Plugin CLI**: `agy plugin validate .agents/plugins/corporate-engineer --strict` aprovado com zero avisos.
