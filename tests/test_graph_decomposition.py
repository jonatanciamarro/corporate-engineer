"""
Characterization + decomposition suite for IMP-0070 / ADR-061:
- Golden dry-run `RunExecutionReport` snapshot and checkpoint phase sequence frozen
  BEFORE moving code out of `run_pipeline` (oracle for behavior-preserving extraction).
- MCP tool catalog contract frozen: the server facade must not change while the
  orchestrator internals are decomposed.
- Structural ratchet: `run_pipeline` LOC must strictly shrink after the extraction.

Update the goldens deliberately with ``CORP_UPDATE_GOLDEN=1``.
"""

from __future__ import annotations

import ast
import json
import os
from pathlib import Path
from typing import Any

import pytest

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
GRAPH_MODULE = WORKSPACE_ROOT / "src" / "corporate_engineer" / "orchestrator" / "graph.py"
GOLDEN_DIR = Path(__file__).resolve().parent / "golden"
PIPELINE_GOLDEN = GOLDEN_DIR / "run_pipeline_dry_run.json"
CATALOG_GOLDEN = GOLDEN_DIR / "mcp_tool_catalog.json"

# IMP-0070 ratchet: 557 LOC originally, 357 after wave 1, 175 after wave 2, 67 after
# wave 3 (setup + orchestration loop extracted) -- inside the ADR-061 target of <= 80.
RUN_PIPELINE_LOC_LIMIT = 67


def _measure_method(name: str) -> int:
    tree = ast.parse(GRAPH_MODULE.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == name:
            return (node.end_lineno or node.lineno) - node.lineno + 1
    raise AssertionError(f"{name} not found in {GRAPH_MODULE}")


def _compare_or_update_golden(path: Path, snapshot: Any) -> None:
    # Normalize tuples/enums through the JSON boundary so the comparison matches
    # exactly what is persisted in the golden file.
    snapshot = json.loads(json.dumps(snapshot, ensure_ascii=False, default=str))
    if os.environ.get("CORP_UPDATE_GOLDEN") == "1" or not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    expected = json.loads(path.read_text(encoding="utf-8"))
    assert snapshot == expected


def _force_heuristic_router(monkeypatch: pytest.MonkeyPatch) -> None:
    """Pin System-One to the deterministic heuristic engine inside the anticipator.

    ``ProactiveAnticipator`` builds ``SystemOneRouter(workspace_root=...)`` lazily;
    with ``models/model_int8.onnx`` present it runs the ONNX NLI, whose semantic
    domain pick differs from the heuristic one. The golden snapshot must be
    identical with and without the local artifact (CI has none).
    """
    from corporate_engineer.orchestrator import anticipator as anticipator_module
    from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine
    from corporate_engineer.system_one.router import SystemOneRouter

    def _heuristic_router(**kwargs: Any) -> SystemOneRouter:
        kwargs.pop("engine", None)
        return SystemOneRouter(engine=HeuristicDecisionEngine(), **kwargs)

    monkeypatch.setattr(anticipator_module, "SystemOneRouter", _heuristic_router)


def _build_graph(tmp_path: Path) -> Any:
    from corporate_engineer.models import TaskInput
    from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph

    return AutonomousEngineeringGraph(
        task=TaskInput(
            ticket_id="IMP-0070",
            description="Caracterizar o pipeline antes da decomposicao do grafo",
            workspace_path=str(tmp_path),
            max_iterations=20,
        )
    )


def _snapshot_report(
    report: Any,
    checkpoint_phases: list[str],
    git_calls: list[tuple[str, Any]],
) -> dict[str, Any]:
    return {
        "status": report.status.value,
        "final_phase": report.final_phase,
        "audit_passed": report.audit_passed,
        "is_simulated": report.is_simulated,
        "dry_run": report.dry_run,
        "iterations": report.iterations,
        "checkpoint_count": len(report.checkpoints_created),
        "checkpoint_phases": checkpoint_phases,
        "test_files": report.test_files,
        "code_changes_count": report.code_changes_count,
        "warnings": report.warnings,
        "adversarial_verdict": report.details.get("adversarial_verdict"),
        "chaos_tdd_scenarios": report.details.get("chaos_tdd_scenarios"),
        "gate_history_len": len(report.details.get("gate_history") or []),
        "phase_history": report.details.get("phase_history"),
        "delivery": report.details.get("delivery"),
        "pr_url": report.details.get("pr_url"),
        "git_calls": git_calls,
        "details_keys": sorted(report.details),
    }


def test_golden_dry_run_pipeline_snapshot(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from corporate_engineer import git_utils

    git_calls: list[tuple[str, Any]] = []

    def fake_ensure_github_auth(repo: Any, allow_web_login: bool = False) -> str:
        git_calls.append(("auth", allow_web_login))
        return "keyring"

    def fake_generate_pr_url(repo_path: Any, ensure_pushed: bool = False) -> dict[str, Any]:
        git_calls.append(("url", ensure_pushed))
        return {"url": "https://example.test/pull/1", "title": "Golden PR"}

    def fake_create_pull_request(**kwargs: Any) -> dict[str, Any]:
        git_calls.append(("create", sorted(kwargs)))
        return {"url": "https://example.test/2"}

    monkeypatch.setattr(git_utils, "ensure_github_auth", fake_ensure_github_auth)
    monkeypatch.setattr(git_utils, "generate_pr_url", fake_generate_pr_url)
    monkeypatch.setattr(git_utils, "get_current_branch", lambda repo: "feat/golden")
    monkeypatch.setattr(git_utils, "find_pr_document", lambda repo, branch: None)
    monkeypatch.setattr(git_utils, "create_pull_request", fake_create_pull_request)

    graph = _build_graph(tmp_path)
    checkpoint_phases: list[str] = []
    original_save = graph.save_checkpoint

    def recording_save(*args: Any, **kwargs: Any) -> Any:
        checkpoint_phases.append(graph.state.phase)
        return original_save(*args, **kwargs)

    monkeypatch.setattr(graph, "save_checkpoint", recording_save)
    # Hermetic characterization: the golden must not depend on the gitignored
    # ONNX artifact (present locally, absent in CI). Pin the deterministic
    # heuristic engine so every environment takes the same decision path.
    _force_heuristic_router(monkeypatch)
    report = graph.run_pipeline(dry_run=True, auto_approve_gates=True, strict_audit=False)

    _compare_or_update_golden(
        PIPELINE_GOLDEN, _snapshot_report(report, checkpoint_phases, git_calls)
    )


def test_mcp_tool_catalog_contract_is_frozen(tmp_path: Path) -> None:
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer

    server = CorporateEngineerMCPServer(workspace_root=tmp_path, allow_mutations=False)
    capabilities = server.get_capabilities()
    snapshot = {
        "registered_tools": list(capabilities.registered_tools),
        "tools": sorted(tool["name"] for tool in server.list_tools()),
    }
    _compare_or_update_golden(CATALOG_GOLDEN, snapshot)


def test_phase_executor_is_exported_and_wired() -> None:
    import corporate_engineer.orchestrator as orchestrator_pkg
    from corporate_engineer.orchestrator.delivery_phases import DeliveryPhaseExecutor
    from corporate_engineer.orchestrator.graph_phases import (
        AuditLoopOutcome,
        GatePhaseOutcome,
        PipelinePhaseExecutor,
        PlanningPhaseOutcome,
    )

    for name in (
        "AuditLoopOutcome",
        "DeliveryPhaseExecutor",
        "GatePhaseOutcome",
        "PipelinePhaseExecutor",
        "PlanningPhaseOutcome",
    ):
        assert name in orchestrator_pkg.__all__
    assert orchestrator_pkg.PipelinePhaseExecutor is PipelinePhaseExecutor
    assert orchestrator_pkg.DeliveryPhaseExecutor is DeliveryPhaseExecutor
    assert GatePhaseOutcome().terminal_report is None
    assert GatePhaseOutcome().reprompt_prompt is None
    assert AuditLoopOutcome().terminal_report is None
    assert AuditLoopOutcome().audit_passed is False
    assert PlanningPhaseOutcome._fields == (
        "anticipation_plan",
        "spec",
        "dialectical_result",
        "terminal_report",
    )


def test_run_pipeline_structural_ratchet() -> None:
    measured = _measure_method("run_pipeline")
    assert measured <= RUN_PIPELINE_LOC_LIMIT, (
        f"run_pipeline is {measured} LOC (limit {RUN_PIPELINE_LOC_LIMIT}); "
        "extract phases into step executors instead of growing the god function."
    )
