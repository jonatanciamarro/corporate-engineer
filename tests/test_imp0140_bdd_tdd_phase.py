from __future__ import annotations

from pathlib import Path

from corporate_engineer.models import RevisedPromptSpec, TaskInput
from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph
from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine
from corporate_engineer.system_one.router import SystemOneRouter


def _graph(tmp_path: Path) -> AutonomousEngineeringGraph:
    return AutonomousEngineeringGraph(
        task=TaskInput(
            ticket_id="IMP-0140",
            description="x",
            workspace_path=str(tmp_path),
            max_iterations=2,
        ),
        router=SystemOneRouter(engine=HeuristicDecisionEngine(), workspace_root=tmp_path),
    )


def _spec() -> RevisedPromptSpec:
    return RevisedPromptSpec(raw_prompt="x", tdd_test_scenarios=["tests/test_demo.py"])


def _seed_spec_and_feature(tmp_path: Path) -> None:
    spec_dir = tmp_path / "docs" / "specs" / "IMP-0140"
    spec_dir.mkdir(parents=True)
    (spec_dir / "requirements.md").write_text("# REQs\n- REQ-IMP-0140-01: demo\n", encoding="utf-8")
    feat_dir = tmp_path / "tests" / "features"
    feat_dir.mkdir(parents=True)
    (feat_dir / "demo.feature").write_text(
        "Feature: demo\n  # REQ-IMP-0140-01\n  Scenario: demo works\n    Given x\n",
        encoding="utf-8",
    )


def test_req_imp0140_medium_includes_bdd_feature_in_tdd_target(tmp_path, monkeypatch):
    """REQ-IMP-0140: MEDIUM com .feature inclui o cen├írio BDD no alvo/test_files."""
    _seed_spec_and_feature(tmp_path)
    graph = _graph(tmp_path)
    monkeypatch.setattr(graph, "save_checkpoint", lambda *a, **k: type("C", (), {"name": "cp"})())
    details: dict = {"anticipation_plan": {"risk_level": "MEDIUM"}}
    graph._phase_executor.run_tdd_phase(_spec(), dry_run=True, details=details)
    assert details["bdd"]["required"] is True
    assert details["bdd"]["satisfied"] is True
    assert any("demo.feature" in t for t in graph.state.test_files)
    assert details["spec_scaffold"]["req_ids"] == ["REQ-IMP-0140-01"]


def test_req_imp0140_medium_without_feature_warns_not_blocks(tmp_path, monkeypatch):
    """REQ-IMP-0140-02: MEDIUM sem .feature registra aviso expl├¡cito sem bloquear."""
    graph = _graph(tmp_path)
    monkeypatch.setattr(graph, "save_checkpoint", lambda *a, **k: type("C", (), {"name": "cp"})())
    details: dict = {"anticipation_plan": {"risk_level": "HIGH"}}
    graph._phase_executor.run_tdd_phase(_spec(), dry_run=True, details=details)
    assert details["bdd"]["required"] is True
    assert details["bdd"]["satisfied"] is False
    assert details["bdd"]["warning"]


def test_req_imp0140_low_skips_bdd(tmp_path, monkeypatch):
    """REQ-IMP-0140-03: LOW segue fast-path sem exigir BDD."""
    _seed_spec_and_feature(tmp_path)
    graph = _graph(tmp_path)
    monkeypatch.setattr(graph, "save_checkpoint", lambda *a, **k: type("C", (), {"name": "cp"})())
    details: dict = {"anticipation_plan": {"risk_level": "LOW"}}
    graph._phase_executor.run_tdd_phase(_spec(), dry_run=True, details=details)
    assert details["bdd"]["required"] is False
