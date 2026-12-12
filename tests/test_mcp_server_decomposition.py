"""
Shift-Left TDD suite for IMP-0071 / ADR-061:
- `mcp/server.py` keeps only the JSON-RPC protocol core, dispatch, envelope
  validation and workspace path confinement, within a structural ratchet.
- Domain tool specs and handlers live in dedicated modules wired into the server.
- The public tool catalog contract is unchanged (shared golden with IMP-0070).
"""

from __future__ import annotations

import ast
import json
from pathlib import Path

import pytest

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
SERVER_MODULE = WORKSPACE_ROOT / "src" / "corporate_engineer" / "mcp" / "server.py"
GOLDEN_CATALOG = Path(__file__).resolve().parent / "golden" / "mcp_tool_catalog.json"

# IMP-0071 ratchet: measured 1390 LOC / 43 methods before the decomposition.
SERVER_LOC_LIMIT = 800
SERVER_METHOD_LIMIT = 20


def _server_tree() -> ast.Module:
    return ast.parse(SERVER_MODULE.read_text(encoding="utf-8"))


def test_server_file_within_structural_budget() -> None:
    loc = len(SERVER_MODULE.read_text(encoding="utf-8").splitlines())
    assert loc <= SERVER_LOC_LIMIT, f"mcp/server.py is {loc} LOC (limit {SERVER_LOC_LIMIT})"


def test_server_class_method_count_is_ratcheted() -> None:
    server_class = next(node for node in _server_tree().body if isinstance(node, ast.ClassDef))
    methods = [member for member in server_class.body if isinstance(member, ast.FunctionDef)]
    assert len(methods) <= SERVER_METHOD_LIMIT, (
        f"CorporateEngineerMCPServer has {len(methods)} methods"
    )


def test_domain_modules_exist_and_are_wired() -> None:
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer
    from corporate_engineer.mcp.tool_handlers import CorporateToolHandlers
    from corporate_engineer.mcp.tool_specs import TOOL_SPECS

    assert TOOL_SPECS
    assert issubclass(CorporateEngineerMCPServer, CorporateToolHandlers)


def test_tool_catalog_contract_unchanged(tmp_path: Path) -> None:
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer

    server = CorporateEngineerMCPServer(workspace_root=tmp_path, allow_mutations=False)
    expected = json.loads(GOLDEN_CATALOG.read_text(encoding="utf-8"))
    assert sorted(tool["name"] for tool in server.list_tools()) == expected["tools"]


def test_core_keeps_path_confinement(tmp_path: Path) -> None:
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer

    server = CorporateEngineerMCPServer(workspace_root=tmp_path, allow_mutations=False)
    assert (
        server._resolve_safe_path("sub/file.txt", ".") == (tmp_path / "sub" / "file.txt").resolve()
    )
    with pytest.raises(PermissionError):
        server._resolve_safe_path("../escape.txt", ".")
