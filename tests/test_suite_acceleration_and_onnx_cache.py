"""Shift-Left TDD suite for IMP-0060 / ADR-051: Test Suite Acceleration.

Covers:
1. Thread-safe process-wide ONNX runtime cache in ``ONNXNLIDecisionEngine`` with
   invalidation by resolved path/size/mtime_ns, loader identity, kill-switch
   ``CORP_DISABLE_ONNX_CACHE``, and public ``clear_onnx_runtime_cache``.
2. ``CHAOS-001`` concurrent cache warmup & atomic/worker-isolated
   ``CachedASTCodebaseIndexer`` (``PYTEST_XDIST_WORKER`` sanitization) and unique
   ``persist_eval_report`` filenames within the same second.
3. Single-pass ``ProactiveAnticipator.anticipate_with_spec`` & ``AutonomousEngineeringGraph``
   ``_router`` propagation compatible with ``ExecutionGraph.@property router``.
4. Pruned ``os.walk`` discovery in ``SemanticCodeEvaluator``, ``BlastRadiusAnalyzer``,
   and ``ASTSelfHealingFixer``.
5. Tier recalibration (``test_imp0031_mutation_sandbox.py``, holdout slow markers) and
   opt-in ``QualityGateRunner.run_tests(..., workers=...)`` without breaking legacy callers.
"""

from __future__ import annotations

import concurrent.futures
import importlib.util
import json
import os
import sys
import types
from pathlib import Path
from typing import Any
from unittest.mock import patch

try:
    import numpy  # noqa: F401
except ImportError:
    pass

import pytest

from corporate_engineer.models import TaskInput
from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine
from corporate_engineer.system_one.router import SystemOneRouter


def _make_fake_model_pair(base_dir: Path, payload: bytes = b"fake-onnx-v1") -> tuple[Path, Path]:
    model_dir = base_dir / "models"
    model_dir.mkdir(parents=True, exist_ok=True)
    model_file = model_dir / "model_int8.onnx"
    tok_file = model_dir / "tokenizer.json"
    model_file.write_bytes(payload)
    tok_file.write_text('{"version":"1.0"}', encoding="utf-8")
    return model_file, tok_file


def _build_fake_ort_and_tokenizers() -> tuple[types.ModuleType, types.ModuleType, dict[str, int]]:
    counts = {"session": 0, "tokenizer": 0}

    class FakeSession:
        def __init__(self, path: str) -> None:
            counts["session"] += 1
            self.path = path

        def get_inputs(self) -> list[Any]:
            return [
                types.SimpleNamespace(name="input_ids"),
                types.SimpleNamespace(name="attention_mask"),
            ]

        def get_outputs(self) -> list[Any]:
            return [types.SimpleNamespace(name="logits")]

        def run(self, _outputs: Any, feed: dict[str, Any]) -> list[list[list[float]]]:
            batch = len(feed["input_ids"])
            return [[[0.1, 2.5] for _ in range(batch)]]

    class FakeEncoding:
        def __init__(self) -> None:
            self.ids = [101, 2003, 102]
            self.attention_mask = [1, 1, 1]
            self.type_ids = [0, 0, 0]

    class FakeTokenizer:
        @classmethod
        def from_file(cls, _path: str) -> FakeTokenizer:
            counts["tokenizer"] += 1
            return cls()

        def enable_truncation(self, **_kwargs: Any) -> None:
            return None

        def encode(self, _premise: str, _hypothesis: str) -> FakeEncoding:
            return FakeEncoding()

        def encode_batch(self, pairs: list[tuple[str, str]]) -> list[FakeEncoding]:
            return [FakeEncoding() for _ in pairs]

    fake_ort = types.ModuleType("onnxruntime")
    fake_ort.InferenceSession = FakeSession  # type: ignore[attr-defined]
    fake_tok = types.ModuleType("tokenizers")
    fake_tok.Tokenizer = FakeTokenizer  # type: ignore[attr-defined]
    return fake_ort, fake_tok, counts


def test_onnx_runtime_cache_hits_and_invalidates_cleanly(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Process cache reuses session/tokenizer across engines and invalidates cleanly."""
    import corporate_engineer
    import corporate_engineer.system_one as sys_one_pkg
    from corporate_engineer.system_one.nli_engine import (
        ONNXNLIDecisionEngine,
        clear_onnx_runtime_cache,
    )

    assert hasattr(corporate_engineer, "clear_onnx_runtime_cache")
    assert hasattr(sys_one_pkg, "clear_onnx_runtime_cache")
    clear_onnx_runtime_cache()
    monkeypatch.delenv("CORP_DISABLE_ONNX_CACHE", raising=False)

    model_file, _ = _make_fake_model_pair(tmp_path)
    fake_ort, fake_tok, counts = _build_fake_ort_and_tokenizers()

    with patch.dict(sys.modules, {"onnxruntime": fake_ort, "tokenizers": fake_tok}):
        eng1 = ONNXNLIDecisionEngine(model_path=model_file, fallback_to_heuristic=False)
        res1 = eng1.decide_noul("state", "hyp", "inst")
        eng2 = ONNXNLIDecisionEngine(model_path=model_file, fallback_to_heuristic=False)
        res2 = eng2.decide_noul("state", "hyp", "inst")

        assert res1.decision == res2.decision
        assert counts["session"] == 1
        assert counts["tokenizer"] == 1

        # Mutate file content/size -> must miss cache immediately
        model_file.write_bytes(b"fake-onnx-v2-changed-bytes")
        eng3 = ONNXNLIDecisionEngine(model_path=model_file, fallback_to_heuristic=False)
        eng3.decide_noul("state", "hyp", "inst")
        assert counts["session"] == 2
        assert counts["tokenizer"] == 2

        # Explicit clear_onnx_runtime_cache forces reload
        clear_onnx_runtime_cache()
        eng4 = ONNXNLIDecisionEngine(model_path=model_file, fallback_to_heuristic=False)
        eng4.decide_noul("state", "hyp", "inst")
        assert counts["session"] == 3
        assert counts["tokenizer"] == 3

        # Kill-switch CORP_DISABLE_ONNX_CACHE=1 bypasses cache
        monkeypatch.setenv("CORP_DISABLE_ONNX_CACHE", "1")
        eng5 = ONNXNLIDecisionEngine(model_path=model_file, fallback_to_heuristic=False)
        eng5.decide_noul("state", "hyp", "inst")
        assert counts["session"] == 4

    # Different mock module classes must never hit stale entry from previous loader
    fake_ort2, fake_tok2, counts2 = _build_fake_ort_and_tokenizers()
    monkeypatch.delenv("CORP_DISABLE_ONNX_CACHE", raising=False)
    with patch.dict(sys.modules, {"onnxruntime": fake_ort2, "tokenizers": fake_tok2}):
        eng6 = ONNXNLIDecisionEngine(model_path=model_file, fallback_to_heuristic=False)
        eng6.decide_noul("state", "hyp", "inst")
        assert counts2["session"] == 1
        assert counts2["tokenizer"] == 1

    clear_onnx_runtime_cache()


def test_onnx_runtime_cache_skips_when_injected_and_handles_concurrency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CHAOS-001: 8-thread cache access is safe and explicit injections do not pollute cache."""
    from corporate_engineer.system_one.nli_engine import (
        ONNXNLIDecisionEngine,
        clear_onnx_runtime_cache,
    )

    clear_onnx_runtime_cache()
    monkeypatch.delenv("CORP_DISABLE_ONNX_CACHE", raising=False)
    model_file, _ = _make_fake_model_pair(tmp_path)
    fake_ort, fake_tok, counts = _build_fake_ort_and_tokenizers()

    with patch.dict(sys.modules, {"onnxruntime": fake_ort, "tokenizers": fake_tok}):
        injected_session = fake_ort.InferenceSession(str(model_file))  # type: ignore[attr-defined]
        injected_eng = ONNXNLIDecisionEngine(
            model_path=model_file,
            session=injected_session,
            fallback_to_heuristic=False,
        )
        injected_eng.decide_noul("state", "hyp", "inst")
        counts_before = dict(counts)

        def _worker(_idx: int) -> bool:
            eng = ONNXNLIDecisionEngine(model_path=model_file, fallback_to_heuristic=False)
            return eng.decide_noul("state", "hyp", "inst").decision

        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(_worker, range(16)))

        assert all(results)
        assert counts["session"] == counts_before["session"] + 1
        assert counts["tokenizer"] == counts_before["tokenizer"] + 1

    clear_onnx_runtime_cache()


def test_cached_ast_indexer_xdist_isolation_sanitization_and_concurrency(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CHAOS-001: PYTEST_XDIST_WORKER isolates/sanitizes cache path and writes atomically."""
    from corporate_engineer.rag.cached_ast_indexer import CachedASTCodebaseIndexer

    for idx in range(5):
        (tmp_path / f"mod_{idx}.py").write_text(f"class Item{idx}:\n    pass\n", encoding="utf-8")

    monkeypatch.setenv("PYTEST_XDIST_WORKER", "../../evil/gw0")
    indexer = CachedASTCodebaseIndexer(root_path=tmp_path)
    assert indexer.cache_path.parent == (tmp_path / ".cache").resolve()
    assert "evilgw0" in indexer.cache_path.name
    assert ".." not in indexer.cache_path.name

    def _run_index(_i: int) -> set[str]:
        worker_idx = CachedASTCodebaseIndexer(root_path=tmp_path)
        return worker_idx.get_all_symbol_names()

    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        outputs = list(pool.map(_run_index, range(12)))

    assert all("Item0" in names and "Item4" in names for names in outputs)
    parsed = json.loads(indexer.cache_path.read_text(encoding="utf-8"))
    assert len(parsed) == 5


def test_persist_eval_report_unique_filenames_same_second(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Two reports persisted in the same second under xdist/parallelism do not overwrite each other."""
    from corporate_engineer.eval import holdout as holdout_mod
    from corporate_engineer.eval.holdout import persist_eval_report
    from corporate_engineer.models import EvalReport

    monkeypatch.setattr(holdout_mod.time, "strftime", lambda *_args, **_kwargs: "20261206T120000Z")
    report = EvalReport(
        total_cases=0,
        excluded_non_applicable=0,
        engines={},
        skipped_engines={},
        split_path=str(tmp_path / "split.jsonl"),
        split_sha256="abc123",
    )
    p1 = persist_eval_report(report, workspace_root=tmp_path)
    p2 = persist_eval_report(report, workspace_root=tmp_path)
    assert p1 != p2
    assert p1.exists() and p2.exists()


def test_graph_single_pass_refine_and_execution_graph_router_compat(tmp_path: Path) -> None:
    """run_pipeline executes refiner.refine once per non-bypassed pass and preserves ExecutionGraph."""
    from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator
    from corporate_engineer.orchestrator.graph import (
        AutonomousEngineeringGraph,
        ExecutionGraph,
    )

    heuristic_router = SystemOneRouter(engine=HeuristicDecisionEngine(), workspace_root=tmp_path)
    anticipator = ProactiveAnticipator(workspace_path=tmp_path, router=heuristic_router)
    plan, spec = anticipator.anticipate_with_spec("Criar worker pool com RLock")
    assert plan.risk_level in ("MEDIUM", "HIGH", "LOW")
    assert "Criar worker pool com RLock" in spec.core_intent

    # ExecutionGraph exposes read-only @property router; inheriting must not raise AttributeError
    exec_graph = ExecutionGraph(
        task=TaskInput(
            ticket_id="CORP-EX-01",
            description="Validar herança sem AttributeError",
            workspace_path=str(tmp_path),
        )
    )
    assert exec_graph.router is not None

    task = TaskInput(
        ticket_id="CORP-SINGLE-PASS",
        description="Ajustar cliente MCP e timeout sem loop de refino duplicado",
        workspace_path=str(tmp_path),
    )
    graph = AutonomousEngineeringGraph(task=task, router=heuristic_router)

    from corporate_engineer.prompt.refiner import ContextAwarePromptRefiner

    refine_calls = 0
    original_refine = ContextAwarePromptRefiner.refine

    def _counting_refine(
        self_refiner: ContextAwarePromptRefiner,
        *args: Any,
        **kwargs: Any,
    ) -> Any:
        nonlocal refine_calls
        refine_calls += 1
        return original_refine(self_refiner, *args, **kwargs)

    with patch.object(ContextAwarePromptRefiner, "refine", new=_counting_refine):
        report = graph.run_pipeline(dry_run=True, auto_deliver=True)

    assert report.ticket_id == "CORP-SINGLE-PASS"
    assert refine_calls == 1


def test_discovery_prunes_ignored_directories(tmp_path: Path) -> None:
    """scorecard, impact, and fixer must prune .venv/.git via os.walk without descending inside."""
    from corporate_engineer.eval.fixer import ASTSelfHealingFixer
    from corporate_engineer.eval.scorecard import SemanticCodeEvaluator
    from corporate_engineer.rag.impact import BlastRadiusAnalyzer

    (tmp_path / "src_real.py").write_text("def real_fn() -> int:\n    return 1\n", encoding="utf-8")
    ignored_venv = tmp_path / ".venv" / "lib" / "site_packages"
    ignored_venv.mkdir(parents=True)
    # Invalid python syntax inside .venv must never be touched/reported by fixer or scorecard
    (ignored_venv / "broken_dep.py").write_text("def broken(:\n", encoding="utf-8")
    (ignored_venv / "dep.py").write_text("def real_fn(): pass\n", encoding="utf-8")

    fixer = ASTSelfHealingFixer(router=SystemOneRouter(engine=HeuristicDecisionEngine()))
    fix_report = fixer.fix_workspace(tmp_path)
    assert fix_report.total_files_analyzed == 1

    evaluator = SemanticCodeEvaluator()
    eval_report = evaluator.evaluate_directory(tmp_path)
    assert eval_report.total_files_evaluated == 1

    analyzer = BlastRadiusAnalyzer(workspace_root=tmp_path)
    py_files = analyzer._discover_python_files()
    assert len(py_files) == 1
    assert py_files[0].name == "src_real.py"


def test_suite_tiers_holdout_markers_and_quality_gate_workers(tmp_path: Path) -> None:
    """Tier calibration, slow holdout markers, and optional QualityGateRunner workers contract."""
    from corporate_engineer.quality.gate import QualityGateRunner
    from tests.suite_tiers import SLOW_TEST_FILES
    from tests.test_evaluation import test_handle_eval_holdout_runs_on_frozen_split
    from tests.test_holdout import test_eval_holdout_cli_and_mcp_tool

    assert "test_imp0031_mutation_sandbox.py" in SLOW_TEST_FILES

    slow_holdout_marks = [
        m.name for m in getattr(test_eval_holdout_cli_and_mcp_tool, "pytestmark", [])
    ]
    slow_eval_marks = [
        m.name for m in getattr(test_handle_eval_holdout_runs_on_frozen_split, "pytestmark", [])
    ]
    assert "slow" in slow_holdout_marks
    assert "slow" in slow_eval_marks

    runner = QualityGateRunner(project_root=tmp_path)
    seen_commands: list[list[str]] = []

    def _fake_subprocess(cmd: list[str], **_kwargs: Any) -> Any:
        seen_commands.append(cmd)
        return types.SimpleNamespace(returncode=0, stdout="1 passed", stderr="")

    with patch("corporate_engineer.quality.gate.subprocess.run", side_effect=_fake_subprocess):
        runner.run_tests(command=["pytest"])
        runner.run_tests(command=["pytest"], workers="auto")

    assert "-n" not in seen_commands[0]
    if importlib.util.find_spec("xdist") is not None:
        assert "-n" in seen_commands[1]
        assert "--dist" in seen_commands[1]
        assert "loadgroup" in seen_commands[1]
    else:
        assert "-n" not in seen_commands[1]

    # Ensure mypy handles os.environ cleanly even if unused in test
    assert isinstance(dict(os.environ), dict)


def test_onnx_xdist_worker_caps_session_threads(monkeypatch: pytest.MonkeyPatch) -> None:
    """Under PYTEST_XDIST_WORKER, _create_onnx_session sets intra/inter_op_num_threads=1."""
    from corporate_engineer.system_one.nli_engine import _create_onnx_session

    captured: dict[str, Any] = {}

    class FakeSessionOptions:
        def __init__(self) -> None:
            self.intra_op_num_threads = 0
            self.inter_op_num_threads = 0

    class FakeORTCls:
        def __init__(self, path: str, sess_options: Any = None) -> None:
            captured["path"] = path
            captured["opts"] = sess_options

    fake_mod = types.SimpleNamespace(SessionOptions=FakeSessionOptions)
    monkeypatch.setenv("PYTEST_XDIST_WORKER", "gw0")
    _create_onnx_session(fake_mod, FakeORTCls, "models/model.onnx")

    assert captured["path"] == "models/model.onnx"
    assert captured["opts"].intra_op_num_threads == 1
    assert captured["opts"].inter_op_num_threads == 1


def test_onnx_runtime_cache_checks_tokenizer_file_before_importing_tokenizers(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """CI Linux parity: missing tokenizer.json reports FileNotFoundError before importing tokenizers."""
    from corporate_engineer.system_one.nli_engine import (
        ONNXNLIDecisionEngine,
        clear_onnx_runtime_cache,
    )
    from corporate_engineer.telemetry import capture_fallback_events

    clear_onnx_runtime_cache()
    monkeypatch.delenv("CORP_DISABLE_ONNX_CACHE", raising=False)
    models_dir = tmp_path / "models"
    models_dir.mkdir(parents=True)
    model_file = models_dir / "model.onnx"
    model_file.write_bytes(b"dummy-onnx")

    fake_ort = types.ModuleType("onnxruntime")
    fake_ort.InferenceSession = lambda _path: object()  # type: ignore[attr-defined]
    with patch.dict("sys.modules", {"onnxruntime": fake_ort, "tokenizers": None}):
        eng = ONNXNLIDecisionEngine(model_path=model_file, fallback_to_heuristic=True)
        with capture_fallback_events() as events:
            decision = eng.decide_choice("Teste", ["architect", "tdd-guide"])

    assert decision.engine_name == "heuristic-fallback"
    assert events
    assert any("tokenizer.json" in (ev.reason + ev.action_required) for ev in events)
    clear_onnx_runtime_cache()
