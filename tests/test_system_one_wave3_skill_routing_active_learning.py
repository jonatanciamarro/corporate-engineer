"""
Shift-Left TDD for IMP-0051 / ADR-045 (System-One Wave 3):
- Top-k skill routing over DAILY (.agents/skills) + LIBRARY (.agents/skills-library)
- Equivalent-mutant filtering in ASTMutationEngine (skipped_equivalent, score honesty)
- Semantic quiz rubric layer in StaffMentorEngine (never lowers deterministic verdict)
- Active learning recorder for low-confidence decisions (JSONL outside git, CHAOS thread-safety)
- Live exposure: MCP tools (skill_route, active_learning_report) + CLI modes
"""

from __future__ import annotations

import json
import threading
from pathlib import Path
from typing import Any

from corporate_engineer.mcp.server import CorporateEngineerMCPServer
from corporate_engineer.mcp.tool_specs import TOOL_SPECS
from corporate_engineer.models import ChoiceDecision, MutationReport, NoulDecision
from corporate_engineer.orchestrator.staff_mentor import StaffMentorEngine
from corporate_engineer.quality.mutation import ASTMutationEngine
from corporate_engineer.system_one.active_learning import (
    DEFAULT_CONFIDENCE_FLOOR,
    SystemOneActiveLearningRecorder,
    summarize_active_learning,
)
from corporate_engineer.system_one.base import SystemOneEngine
from corporate_engineer.system_one.skill_router import SystemOneSkillRouter

REPO_ROOT = Path(__file__).resolve().parents[1]


class _StubEngine(SystemOneEngine):
    """Deterministic stub: fixed confidence, configurable noul verdict."""

    def __init__(self, confidence: float = 0.4, noul_decision: bool = True) -> None:
        self.confidence = confidence
        self.noul_decision = noul_decision
        self.noul_calls = 0
        self.choice_calls = 0

    def is_available(self) -> bool:
        return True

    def decide_choice(
        self, state: str, choices: list[str] | dict[str, str], instructions: str | None = None
    ) -> ChoiceDecision:
        self.choice_calls += 1
        first = choices[0] if isinstance(choices, list) else next(iter(choices))
        return ChoiceDecision(
            choice=first,
            confidence=self.confidence,
            rationale="stub",
            engine_name="stub",
            probabilities={},
        )

    def decide_noul(
        self, state: str, hypothesis: str, instructions: str | None = None
    ) -> NoulDecision:
        self.noul_calls += 1
        return NoulDecision(
            decision=self.noul_decision,
            probability=0.9,
            rationale="stub",
            engine_name="stub",
        )

    def decide_score(
        self, state: str, rubric: list[str] | dict[str, Any], instructions: str | None = None
    ) -> Any:
        raise NotImplementedError("score not used in wave 3 tests")

    def evaluate(self, state: str, questions: dict[str, Any]) -> Any:
        raise NotImplementedError("evaluate not used in wave 3 tests")


def _write_skill(root: Path, bucket: str, name: str, description: str) -> None:
    skill_dir = root / ".agents" / bucket / name
    skill_dir.mkdir(parents=True, exist_ok=True)
    (skill_dir / "SKILL.md").write_text(
        "---\n"
        f"name: {name}\n"
        f'description: "{description}"\n'
        "metadata:\n"
        "  origin: ECC\n"
        "---\n\n# Skill\n",
        encoding="utf-8",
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
    assert response is not None
    payload = response["result"]
    assert payload["isError"] is False, f"tool {name} errored: {payload}"
    return json.loads(payload["content"][0]["text"])


# ---------------------------------------------------------------- skill routing


def test_skill_router_indexes_daily_and_library(tmp_path: Path) -> None:
    """Router indexes both buckets from SKILL.md frontmatter without external deps."""
    _write_skill(tmp_path, "skills", "tdd-workflow", "write a failing test first then refactor")
    _write_skill(tmp_path, "skills", "secret-scan", "scan credentials and leaked tokens")
    _write_skill(tmp_path, "skills-library", "azure-deploy", "deploy azure cloud infrastructure")

    router = SystemOneSkillRouter(workspace_root=tmp_path, engine=_StubEngine())
    report = router.route_top_k("write a failing test first then refactor coverage", k=1)

    assert report.total_indexed == 3
    assert len(report.candidates) == 1
    top = report.candidates[0]
    assert top.name == "tdd-workflow"
    assert top.bucket == "DAILY"
    assert top.score > 0


def test_skill_router_semantic_rerank_uses_engine_when_lexical_zero(tmp_path: Path) -> None:
    """Zero lexical overlap triggers engine rerank over the indexed candidates."""
    _write_skill(tmp_path, "skills", "secret-scan", "scan credentials and leaked tokens")
    _write_skill(tmp_path, "skills-library", "azure-deploy", "deploy azure infrastructure")

    engine = _StubEngine(confidence=0.9)
    router = SystemOneSkillRouter(workspace_root=tmp_path, engine=engine)
    report = router.route_top_k("provisionar ambiente na nuvem", k=1)

    assert engine.choice_calls == 1
    assert report.candidates
    assert report.engine_name == "stub"


def test_skill_router_deterministic_without_engine(tmp_path: Path) -> None:
    """No engine injected: pure lexical fast-guard, no NLI, deterministic order."""
    _write_skill(tmp_path, "skills", "tdd-workflow", "write a failing test first then refactor")
    _write_skill(tmp_path, "skills", "secret-scan", "scan credentials and leaked tokens")

    router = SystemOneSkillRouter(workspace_root=tmp_path, engine=None)
    report = router.route_top_k("scan leaked credentials in repo", k=2, semantic_rerank=False)

    assert next(c.name for c in report.candidates) == "secret-scan"
    assert report.fallback_reason is None or "lexical" in (report.fallback_reason or "")


# ------------------------------------------------------- equivalent mutants


def _mutation_workspace(tmp_path: Path) -> tuple[Path, Path]:
    target = tmp_path / "sample.py"
    target.write_text(
        "def bigger(a: int, b: int) -> bool:\n"
        "    if a > b:\n"
        "        return True\n"
        "    return False\n",
        encoding="utf-8",
    )
    test = tmp_path / "test_sample.py"
    test.write_text(
        "from sample import bigger\n\n"
        "def test_bigger():\n"
        "    assert bigger(2, 1) is True\n"
        "    assert bigger(1, 2) is False\n",
        encoding="utf-8",
    )
    return target, test


def test_mutation_engine_skips_equivalent_points(tmp_path: Path) -> None:
    """Router-flagged equivalent points are skipped and audited in the report."""
    target, test = _mutation_workspace(tmp_path)

    class _EquivalentRouter:
        engine = _StubEngine(noul_decision=True)

    engine = ASTMutationEngine(workspace_root=tmp_path, router=_EquivalentRouter())
    report = engine.run_mutation_testing(
        target_file=target, test_file=test, max_mutants=10, use_temp_sandbox=True
    )

    assert isinstance(report, MutationReport)
    assert report.skipped_equivalent >= 1
    assert report.total_mutants + report.skipped_equivalent >= report.total_mutants


def test_mutation_engine_without_router_executes_all_points(tmp_path: Path) -> None:
    """Backward compatibility: no router injected, nothing is skipped."""
    target, test = _mutation_workspace(tmp_path)

    engine = ASTMutationEngine(workspace_root=tmp_path)
    report = engine.run_mutation_testing(
        target_file=target, test_file=test, max_mutants=10, use_temp_sandbox=True
    )

    assert report.skipped_equivalent == 0
    assert report.total_mutants >= 1


# ------------------------------------------------------------ mentor rubric


def test_quiz_semantic_layer_upgrades_feedback() -> None:
    """Semantic entailment adds score bonus without ever lowering the deterministic grade."""
    from corporate_engineer.models import StaffQuizQuestion

    question = StaffQuizQuestion(
        question_id="Q1",
        prompt="Como você protegeria o cache compartilhado?",
        expected_rubric=["lock", "imutabilidade"],
        target_level="Senior/Staff",
    )
    base_engine = StaffMentorEngine(workspace_root=REPO_ROOT)
    deterministic = base_engine.evaluate_quiz_answer(
        question,
        "Usaria um lock de reentrância por processo e DTOs imutáveis, com rollback e testes.",
    )

    class _ProRouter:
        engine = _StubEngine(noul_decision=True)

    boosted = StaffMentorEngine(workspace_root=REPO_ROOT, router=_ProRouter()).evaluate_quiz_answer(
        question,
        "Usaria um lock de reentrância por processo e DTOs imutáveis, com rollback e testes.",
    )

    assert boosted.score_out_of_10 >= deterministic.score_out_of_10
    assert any("semântica" in s.lower() for s in boosted.strengths)


# ---------------------------------------------------------- active learning


def test_recorder_persists_only_low_confidence_samples(tmp_path: Path) -> None:
    """Samples at/above the floor are ignored; below-floor lines land as valid JSON."""
    recorder = SystemOneActiveLearningRecorder(workspace_root=tmp_path, threshold=0.65)

    assert DEFAULT_CONFIDENCE_FLOOR == 0.65
    assert recorder.record("choice", "route_agent", 0.9, "stub") is False

    leaked_token = "ghp_" + "a" * 36
    assert (
        recorder.record("choice", "route_agent", 0.4, "stub", state=f"token: {leaked_token}")
        is True
    )
    out_file = tmp_path / "data" / "active_learning" / "low_confidence.jsonl"
    lines = out_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 1
    payload = json.loads(lines[0])
    assert payload["confidence"] == 0.4
    assert payload["decision_type"] == "choice"
    assert leaked_token not in lines[0]
    assert payload["state_preview"] == "[REDACTED_SECRET]"


def test_router_records_low_confidence_decisions(tmp_path: Path) -> None:
    """SystemOneRouter wired with the recorder captures sub-floor decisions."""
    from corporate_engineer.system_one.router import SystemOneRouter

    recorder = SystemOneActiveLearningRecorder(workspace_root=tmp_path, threshold=0.65)
    router = SystemOneRouter(engine=_StubEngine(confidence=0.4), learning_recorder=recorder)
    router.route_agent("escolha o subagente para revisar o diff")

    out_file = tmp_path / "data" / "active_learning" / "low_confidence.jsonl"
    assert out_file.exists()
    assert len(out_file.read_text(encoding="utf-8").splitlines()) == 1


def test_recorder_survives_concurrent_writes(tmp_path: Path) -> None:
    """CHAOS (VULN-001): N threads writing concurrently lose no line and corrupt nothing."""
    recorder = SystemOneActiveLearningRecorder(workspace_root=tmp_path, threshold=0.65)
    threads = 8
    per_thread = 12

    def _worker() -> None:
        for i in range(per_thread):
            recorder.record("choice", "route_agent", 0.4 + i * 0.001, "stub", state=f"s-{i}")

    workers = [threading.Thread(target=_worker) for _ in range(threads)]
    for worker in workers:
        worker.start()
    for worker in workers:
        worker.join()

    lines = (
        (tmp_path / "data" / "active_learning" / "low_confidence.jsonl")
        .read_text(encoding="utf-8")
        .splitlines()
    )
    assert len(lines) == threads * per_thread
    for line in lines:
        assert json.loads(line)["decision_type"] == "choice"


def test_summarize_active_learning(tmp_path: Path) -> None:
    """Summary aggregates counts by engine and decision type from the JSONL."""
    recorder = SystemOneActiveLearningRecorder(workspace_root=tmp_path, threshold=0.65)
    recorder.record("choice", "route_agent", 0.4, "stub")
    recorder.record("noul", "assess_risk", 0.5, "onnx")

    report = summarize_active_learning(
        tmp_path / "data" / "active_learning" / "low_confidence.jsonl"
    )

    assert report.total_samples == 2
    assert report.by_engine == {"stub": 1, "onnx": 1}
    assert report.by_decision_type == {"choice": 1, "noul": 1}
    assert report.threshold == 0.65


# ------------------------------------------------------------- live exposure


def test_wave3_mcp_tools_registered_and_read_only() -> None:
    """skill_route and active_learning_report are live, read-only MCP tools."""
    specs = {spec.name: spec for spec in TOOL_SPECS}
    for tool_name in ("skill_route", "active_learning_report"):
        assert tool_name in specs
        assert specs[tool_name].mutating is False

    server = CorporateEngineerMCPServer(workspace_root=REPO_ROOT)
    listed = {tool["name"] for tool in server.list_tools()}
    assert {"skill_route", "active_learning_report"}.issubset(listed)


def test_skill_route_mcp_tool_on_real_repository() -> None:
    """The real repository exposes 300+ indexed skills through the tool."""
    server = CorporateEngineerMCPServer(workspace_root=REPO_ROOT)
    data = _call_tool(
        server, "skill_route", {"prompt": "write a failing test first then refactor", "k": 2}
    )

    assert data["total_indexed"] >= 300
    assert len(data["candidates"]) <= 2
    assert any("tdd" in c["name"] for c in data["candidates"])


def test_active_learning_report_mcp_tool(tmp_path: Path) -> None:
    """Report tool summarizes persisted low-confidence samples read-only."""
    recorder = SystemOneActiveLearningRecorder(workspace_root=tmp_path, threshold=0.65)
    recorder.record("choice", "route_agent", 0.4, "stub")

    server = CorporateEngineerMCPServer(workspace_root=tmp_path)
    data = _call_tool(server, "active_learning_report", {})

    assert data["report"]["total_samples"] == 1
    assert data["report"]["by_engine"] == {"stub": 1}


def test_cli_skill_route_and_active_learning(tmp_path: Path, capsys: Any) -> None:
    """CLI modes: decide --mode skill-route and dataset active-learning."""
    import os

    from corporate_engineer.cli.main import main as cli_main

    cwd = os.getcwd()
    os.chdir(tmp_path)
    try:
        assert (
            cli_main(
                [
                    "decide",
                    "write a failing test first then refactor",
                    "--mode",
                    "skill-route",
                    "--engine",
                    "heuristic",
                    "--format",
                    "json",
                ]
            )
            == 0
        )
        captured = capsys.readouterr()
        assert "total_indexed" in captured.out

        assert cli_main(["dataset", "active-learning", "--format", "json"]) == 0
        captured = capsys.readouterr()
        assert "total_samples" in captured.out
    finally:
        os.chdir(cwd)
