"""
Shift-Left TDD for IMP-0052 / ADR-044: runtime activation of the 6 promoted capabilities.

Covers the new read-only MCP tools (pipeline_checkpoint, swarm_consensus, quality_gate,
mutation_plan, hub_prune_tools, dataset_extract), the Stop-hook quality gate and the
CHAOS-001 cancellation scenario (hook must always emit ``{}`` and never break the loop).
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import tempfile
from pathlib import Path
from types import ModuleType

import pytest

from corporate_engineer.mcp.server import CorporateEngineerMCPServer
from corporate_engineer.mcp.tool_specs import TOOL_SPECS
from corporate_engineer.quality.gate import QualityGateRunner

REPO_ROOT = Path(__file__).resolve().parents[1]
RUNTIME_TOOLS = (
    "pipeline_checkpoint",
    "swarm_consensus",
    "quality_gate",
    "mutation_plan",
    "hub_prune_tools",
    "dataset_extract",
)


def _call_tool(server: CorporateEngineerMCPServer, name: str, arguments: dict) -> dict:
    response = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
    )
    assert response is not None, f"no response for tool {name}"
    payload = response["result"]
    assert payload["isError"] is False, f"tool {name} errored: {payload}"
    data = json.loads(payload["content"][0]["text"])
    assert isinstance(data, dict)
    return data


def _load_turnover_hook() -> ModuleType:
    path = REPO_ROOT / ".agents" / "orchestration" / "hooks" / "session_turnover_gate.py"
    spec = importlib.util.spec_from_file_location("session_turnover_gate_under_test", path)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_runtime_tools_are_registered_and_read_only() -> None:
    """Every IMP-0052 runtime tool must be exposed and non-mutating."""
    specs = {spec.name: spec for spec in TOOL_SPECS}
    for tool_name in RUNTIME_TOOLS:
        assert tool_name in specs, f"missing MCP tool spec: {tool_name}"
        assert specs[tool_name].mutating is False

    server = CorporateEngineerMCPServer(workspace_root=REPO_ROOT)
    listed = {tool["name"] for tool in server.list_tools()}
    assert set(RUNTIME_TOOLS).issubset(listed)


def test_pipeline_checkpoint_exposes_fsm_phases_and_mermaid() -> None:
    """The graph capability must expose the full FSM lifecycle as data."""
    server = CorporateEngineerMCPServer(workspace_root=REPO_ROOT)
    data = _call_tool(server, "pipeline_checkpoint", {"include_mermaid": True})

    assert data["phases"][0] == "PLANNING"
    assert data["phases"][-1] == "DELIVER"
    assert data["mermaid"].startswith("flowchart TD")
    assert any(item["to"] == "REVERIFY" for item in data["transitions"])


def test_swarm_consensus_returns_deterministic_report() -> None:
    """Swarm consensus must produce a structured multi-role report without mutating state."""
    server = CorporateEngineerMCPServer(workspace_root=REPO_ROOT)
    data = _call_tool(
        server,
        "swarm_consensus",
        {
            "target_description": "Validar isolamento dos testes de wiring",
            "reviewer_roles": ["code-reviewer", "architect"],
            "max_workers": 2,
        },
    )

    assert "Validar isolamento" in data["goal"]
    assert data["total_agents"] == 2
    assert data["successful_tasks"] + data["skipped_tasks"] + data["failed_tasks"] == 2
    assert data["aggregated_consensus"]


def test_quality_gate_runs_fast_checks_on_repository() -> None:
    """The quality gate tool must run secret scan + wiring/reachability checks."""
    server = CorporateEngineerMCPServer(workspace_root=REPO_ROOT)
    data = _call_tool(
        server,
        "quality_gate",
        {"include_secret_scan": True, "include_wiring": True},
    )

    assert data["secret_scan"]["passed"] is True
    assert data["wiring"]["runtime_reachability"]["passed"] is True
    assert data["passed"] is True


def test_mutation_plan_lists_points_without_touching_files(tmp_path: Path) -> None:
    """Mutation planning must be read-only: files keep their exact bytes."""
    target = tmp_path / "sample.py"
    target.write_text(
        "def bigger(a: int, b: int) -> bool:\n    return a > b\n",
        encoding="utf-8",
    )
    before = target.read_bytes()

    server = CorporateEngineerMCPServer(workspace_root=tmp_path)
    data = _call_tool(server, "mutation_plan", {"target_path": "sample.py"})

    assert data["total_points"] >= 1
    assert data["files"][0]["file"] == "sample.py"
    assert target.read_bytes() == before


def test_hub_prune_tools_ranks_exposed_tools(tmp_path: Path) -> None:
    """Hub pruning must rank the server's own tool catalog for a prompt."""
    server = CorporateEngineerMCPServer(workspace_root=tmp_path)
    data = _call_tool(
        server,
        "hub_prune_tools",
        {"prompt": "calcular blast radius de um arquivo alterado", "max_tools": 3},
    )

    assert 1 <= len(data["tools"]) <= 3
    assert "blast_radius" in data["tools"]


def test_dataset_extract_writes_only_inside_temp_sandbox(tmp_path: Path) -> None:
    """Wave 2 dataset generation must never write inside the workspace."""
    server = CorporateEngineerMCPServer(workspace_root=tmp_path)
    data = _call_tool(server, "dataset_extract", {"count": 2, "include_wave2": True})

    export_path = Path(data["export_path"]).resolve()
    assert export_path.exists()
    assert tmp_path.resolve() not in export_path.parents
    assert Path(tempfile.gettempdir()).resolve() == export_path.parent
    assert data["total_samples"] > 0
    assert "failure_triage" in data["task_distribution"]


def test_session_turnover_gate_reports_quality_problems(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """The Stop hook must surface fast quality gate failures without mutating state."""
    module = _load_turnover_hook()

    monkeypatch.setattr(
        QualityGateRunner,
        "run_secret_scan",
        lambda self: {"passed": False, "findings": [{"file": "x.py", "line": 1}]},
    )
    monkeypatch.setattr(
        QualityGateRunner,
        "run_wiring_audit",
        lambda self, strict_reachability=False: {
            "passed": True,
            "runtime_reachability": {"passed": True},
        },
    )

    module.run_session_turnover_gate_hook()

    captured = capsys.readouterr()
    verdict = json.loads(captured.out)
    assert verdict["decision"] == "block"
    assert "secret_scan" in verdict["reason"]
    assert "quality gate" in captured.err.lower()


def test_chaos_001_turnover_gate_survives_cancellation_and_timeout(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """CHAOS-001: a timeout inside the gate must not break the agent loop."""
    module = _load_turnover_hook()

    def _raise_timeout(self) -> dict:
        raise subprocess.TimeoutExpired(cmd="quality-gate", timeout=15)

    monkeypatch.setattr(QualityGateRunner, "run_secret_scan", _raise_timeout)

    module.run_session_turnover_gate_hook()

    captured = capsys.readouterr()
    verdict = json.loads(captured.out)
    assert verdict["decision"] == "block"
    assert "quality gate" in verdict["reason"].lower()
