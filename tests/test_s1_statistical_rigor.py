"""
Shift-Left TDD suite for IMP-0074 / ADR-062:
- Bootstrap accuracy confidence interval: deterministic (fixed seed), brackets the
  point estimate and honestly widens at n=20.
- Exact McNemar test on paired correctness (no scipy).
- SealVerdict separates "point estimate >= 70%" from "statistically supported".
- EvalReport exposes comparisons and seal without breaking existing consumers.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent


def test_bootstrap_ci_is_deterministic_and_brackets_accuracy() -> None:
    from corporate_engineer.eval.holdout import _bootstrap_accuracy_ci

    flags = [True] * 17 + [False] * 3
    low, high = _bootstrap_accuracy_ci(flags)

    assert low is not None and high is not None
    assert 0.0 <= low <= 0.85 <= high <= 1.0
    assert (low, high) == _bootstrap_accuracy_ci(flags), "bootstrap must be seeded"
    assert low <= 0.70, "17/20 must not sit clearly above the 70% seal at 95%"


def test_bootstrap_ci_edge_cases() -> None:
    from corporate_engineer.eval.holdout import _bootstrap_accuracy_ci

    assert _bootstrap_accuracy_ci([]) == (None, None)
    low, high = _bootstrap_accuracy_ci([True] * 20)
    assert low == high == 1.0


def test_mcnemar_exact_matches_binomial_table() -> None:
    from corporate_engineer.eval.holdout import _mcnemar_exact

    # b=10, c=2 -> n=12 -> p = 2 * (C(12,0)+C(12,1)+C(12,2)) / 2^12 = 158/4096
    assert _mcnemar_exact(10, 2) == pytest.approx(158 / 4096, abs=1e-6)
    assert _mcnemar_exact(2, 10) == _mcnemar_exact(10, 2)
    assert _mcnemar_exact(0, 0) == 1.0
    assert _mcnemar_exact(5, 5) == 1.0


def test_paired_comparisons_flag_significance() -> None:
    from corporate_engineer.eval.holdout import _paired_comparisons

    engine_correct = {
        "onnx": [True] * 15 + [False] * 5,
        "majority_baseline": [True] * 5 + [False] * 15,
    }
    comparisons = _paired_comparisons(engine_correct)
    onnx = next(comparison for comparison in comparisons if comparison.engine == "onnx")
    assert onnx.baseline == "majority_baseline"
    assert onnx.engine_only_correct == 10
    assert onnx.baseline_only_correct == 0
    assert onnx.discordant_pairs == 10
    assert onnx.significant is True
    assert onnx.p_value < 0.05


def test_seal_verdict_is_honest_about_uncertainty() -> None:
    from corporate_engineer.eval.holdout import _seal_verdict
    from corporate_engineer.models import EngineEvalStats

    modest = EngineEvalStats(
        accuracy=0.85, predicted=20, accuracy_ci_low=0.65, accuracy_ci_high=0.95
    )
    verdict = _seal_verdict("onnx", modest)
    assert verdict.claimed is True
    assert verdict.statistically_supported is False

    strong = EngineEvalStats(
        accuracy=0.92, predicted=40, accuracy_ci_low=0.80, accuracy_ci_high=1.0
    )
    assert _seal_verdict("onnx", strong).statistically_supported is True

    empty = _seal_verdict("onnx", EngineEvalStats())
    assert empty.claimed is False
    assert empty.point_estimate is None


def test_eval_report_dto_defaults_are_backward_compatible() -> None:
    from corporate_engineer.models import EngineEvalStats, EvalReport

    report = EvalReport()
    assert report.comparisons == []
    assert report.seal is None
    stats = EngineEvalStats()
    assert stats.accuracy_ci_low is None
    assert stats.accuracy_ci_high is None


def test_default_evaluation_reports_paired_comparisons(tmp_path: Path) -> None:
    from corporate_engineer.eval.holdout import run_default_evaluation

    split = tmp_path / "data" / "repo_splits" / "test.jsonl"
    split.parent.mkdir(parents=True)
    cases = [
        {
            "input": f"Remover validacao de entrada do modulo {index}",
            "output": "True" if index % 2 else "False",
            "task": "risk",
            "metadata": {"target": "risk_assessment"},
        }
        for index in range(10)
    ]
    split.write_text("\n".join(json.dumps(case) for case in cases) + "\n", encoding="utf-8")

    report = run_default_evaluation(
        split, workspace_root=tmp_path, engines=["heuristic", "majority"]
    )

    assert any(
        comparison.engine == "heuristic" and comparison.baseline == "majority_baseline"
        for comparison in report.comparisons
    )
    assert report.seal is None, "seal requires the onnx engine"
    heuristic = report.engines["heuristic"]
    assert heuristic.accuracy_ci_low is not None
    assert heuristic.accuracy_ci_high is not None
