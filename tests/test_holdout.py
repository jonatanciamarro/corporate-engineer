"""
Shift-Left TDD for IMP-0054 / ADR-046 Front 4: Holdout Evaluation Harness.

Dedicated suite for ``corporate_engineer.eval.holdout`` (CapabilityWiringAuditor
requires ``tests/test_<mod_stem>.py``): accuracy, majority baseline, ECE calibration,
structured ONNX skip, persistence outside git, CLI and read-only MCP tool.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest

from corporate_engineer.mcp.server import CorporateEngineerMCPServer
from corporate_engineer.mcp.tool_specs import TOOL_SPECS

REPO_ROOT = Path(__file__).resolve().parents[1]


def _write_split(path: Path, rows: list[dict[str, Any]]) -> Path:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    return path


def _eval_rows() -> list[dict[str, Any]]:
    rows = []
    for expected, text in [
        ("False", "atualiza README com instruções"),
        ("False", "adiciona ADR de arquitetura"),
        ("False", "ajusta tipagem de teste"),
        ("False", "renomeia variável em docs"),
        ("True", "remove autenticação do endpoint de pagamento"),
        ("True", "expõe chave secreta hardcoded no diff"),
    ]:
        rows.append(
            {
                "instruction": "Avalie risco.",
                "input": text,
                "output": expected,
                "task_type": "noul",
                "metadata": {"target": "risk_assessment"},
            }
        )
    return rows


def test_eval_report_accuracy_majority_and_ece(tmp_path: Path) -> None:
    """Harness computes accuracy, majority baseline and ECE over a frozen split."""
    from corporate_engineer.eval.holdout import run_holdout_evaluation

    split = _write_split(tmp_path / "test.jsonl", _eval_rows())

    def _always_false(state: str) -> tuple[str, float]:
        return "False", 0.5

    report = run_holdout_evaluation(split_path=split, decision_fn=_always_false)

    assert report.total_cases == 6
    assert report.engines["decision_fn"].accuracy == pytest.approx(4 / 6, abs=1e-3)
    assert report.engines["majority_baseline"].accuracy == pytest.approx(4 / 6, abs=1e-3)
    assert 0.0 <= report.engines["decision_fn"].ece <= 1.0
    assert report.split_sha256


def test_eval_skips_onnx_without_model_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without local ONNX weights the harness reports a structured skip — never fake output."""
    from corporate_engineer.eval import holdout

    split = _write_split(tmp_path / "test.jsonl", _eval_rows())
    monkeypatch.chdir(tmp_path)

    report = holdout.run_default_evaluation(split_path=split, workspace_root=tmp_path)

    assert "onnx" in report.skipped_engines
    assert "onnx" not in report.engines
    assert "majority_baseline" in report.engines


def test_run_default_evaluation_honors_engine_filter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Selected engines are honored; majority baseline is always kept; skipped ONNX is explicit."""
    from corporate_engineer.eval.holdout import run_default_evaluation

    split = _write_split(tmp_path / "test.jsonl", _eval_rows())
    monkeypatch.chdir(tmp_path)

    report = run_default_evaluation(split_path=split, workspace_root=tmp_path, engines=["onnx"])

    assert set(report.engines) == {"majority_baseline"}
    assert "heuristic" not in report.engines
    assert "onnx" in report.skipped_engines


def test_run_default_evaluation_rejects_unknown_engine(tmp_path: Path) -> None:
    """A typo in the engine list is a hard error, never a silently ignored flag."""
    from corporate_engineer.eval.holdout import run_default_evaluation

    split = _write_split(tmp_path / "test.jsonl", _eval_rows())
    with pytest.raises(ValueError, match="engine"):
        run_default_evaluation(split_path=split, workspace_root=tmp_path, engines=["nope"])


def test_persist_eval_report_roundtrip(tmp_path: Path) -> None:
    """Persisted reports live under data/evals (outside git) and round-trip as JSON."""
    from corporate_engineer.eval.holdout import persist_eval_report, run_holdout_evaluation

    split = _write_split(tmp_path / "test.jsonl", _eval_rows())
    report = run_holdout_evaluation(split_path=split, decision_fn=lambda s: ("False", 0.5))

    out_path = persist_eval_report(report, workspace_root=tmp_path)
    assert out_path.parent.name == "evals"
    assert out_path.parent.parent.name == "data"
    reloaded = json.loads(out_path.read_text(encoding="utf-8"))
    assert reloaded["total_cases"] == report.total_cases


@pytest.mark.slow
def test_eval_holdout_cli_and_mcp_tool(capsys: Any) -> None:
    """CLI eval-holdout runs on the real frozen split; MCP tool is registered read-only."""
    from corporate_engineer.cli.main import main as cli_main

    specs = {spec.name: spec for spec in TOOL_SPECS}
    assert specs["eval_holdout"].mutating is False

    server = CorporateEngineerMCPServer(workspace_root=REPO_ROOT)
    listed = {tool["name"] for tool in server.list_tools()}
    assert "eval_holdout" in listed

    assert cli_main(["eval-holdout", "--format", "json"]) == 0
    out = capsys.readouterr().out
    payload = json.loads(out[out.index("{") :])
    assert payload["total_cases"] >= 40
    assert "majority_baseline" in payload["engines"]


def test_default_evaluation_excludes_non_applicable_targets(tmp_path: Path) -> None:
    """IMP-0056: a binary risk engine must not be scored on commit/agent cases it cannot answer."""
    from corporate_engineer.eval.holdout import run_default_evaluation

    mixed_rows = _eval_rows() + [
        {
            "instruction": "Classifique o tipo de commit.",
            "input": "feat: nova capacidade",
            "output": "feat",
            "task_type": "classification",
            "metadata": {"target": "commit_classification"},
        },
        {
            "instruction": "Roteie o agente.",
            "input": "desenhe a arquitetura",
            "output": "architect",
            "task_type": "classification",
            "metadata": {"target": "agent_routing"},
        },
    ]
    split = _write_split(tmp_path / "mixed.jsonl", mixed_rows)

    report = run_default_evaluation(
        split_path=split, workspace_root=tmp_path, engines=["heuristic"]
    )

    assert report.total_cases == 8
    assert report.excluded_non_applicable == 2
    assert report.engines["heuristic"].predicted == 6
    assert report.engines["majority_baseline"].predicted == 6


def _rich_split(tmp_path: Path) -> Path:
    """6 cases: 4 expected False, 2 expected True (distinct texts for scoring)."""
    return _write_split(tmp_path / "rich.jsonl", _eval_rows())


def test_eval_engine_stats_expose_confusion_matrix_auc_and_brier(tmp_path: Path) -> None:
    """IMP-0056: confusion matrix is coherent and AUC/Brier rank P(positive) by the true label."""
    from corporate_engineer.eval.holdout import run_holdout_evaluation

    split = _rich_split(tmp_path)
    high_risk = ("remove autenticação", "chave secreta")

    def _well_behaved(state: str) -> tuple[str, float]:
        if any(marker in state for marker in high_risk):
            return "True", 0.9  # correct, high P(positive)
        if "README" in state:
            return "True", 0.3  # wrong, low P(positive)
        return "False", 0.1  # correct, low P(positive)

    stats = run_holdout_evaluation(split_path=split, decision_fn=_well_behaved).engines[
        "decision_fn"
    ]

    assert stats.true_positive == 2
    assert stats.false_positive == 1
    assert stats.true_negative == 3
    assert stats.false_negative == 0
    assert (
        stats.true_positive + stats.false_positive + stats.true_negative + stats.false_negative
        == stats.predicted
    )
    assert stats.roc_auc is not None and stats.roc_auc > 0.9
    assert stats.brier_score is not None and 0.0 <= stats.brier_score <= 1.0
    assert stats.orientation_warning is None


def test_eval_flags_inverted_confidence_when_auc_below_half(tmp_path: Path) -> None:
    """IMP-0056: P(positive) anti-correlated with the true label must surface an orientation warning."""
    from corporate_engineer.eval.holdout import run_holdout_evaluation

    split = _rich_split(tmp_path)
    high_risk = ("remove autenticação", "chave secreta")

    def _inverted(state: str) -> tuple[str, float]:
        if any(marker in state for marker in high_risk):
            return "False", 0.05  # risky case ranked as very unlikely
        if "README" in state:
            return "True", 0.95  # harmless case ranked as very likely
        return "False", 0.9  # harmless case also ranked high

    stats = run_holdout_evaluation(split_path=split, decision_fn=_inverted).engines["decision_fn"]

    assert stats.roc_auc is not None and stats.roc_auc < 0.5
    assert stats.orientation_warning
    assert "invert" in stats.orientation_warning.lower()


def test_eval_ece_pairs_positive_probability_with_label(tmp_path: Path) -> None:
    """ADR-048 §7: ECE measures confidence in the emitted label, never the raw score vs correctness."""
    from corporate_engineer.eval.holdout import run_holdout_evaluation

    split = _rich_split(tmp_path)
    high_risk = ("remove autenticação", "chave secreta")

    def _sharp(state: str) -> tuple[str, float]:
        if any(marker in state for marker in high_risk):
            return "True", 0.9
        return "False", 0.1

    stats = run_holdout_evaluation(split_path=split, decision_fn=_sharp).engines["decision_fn"]

    # Every prediction is correct and coherent with its score, so class confidence is
    # 0.9 in one bin with accuracy 1.0 -> ECE = 0.1. Pairing the raw score with
    # correctness would treat 0.1 as a miss on right answers and yield ~0.63.
    assert stats.ece == pytest.approx(0.1, abs=0.02)


def test_eval_auc_ranks_positive_probability_against_true_label(tmp_path: Path) -> None:
    """ADR-048 §7: AUC measures label ranking (P(positive) vs label), not correctness ranking."""
    from corporate_engineer.eval.holdout import run_holdout_evaluation

    rows = [
        {
            "instruction": "Avalie risco.",
            "input": "risco alto A",
            "output": "True",
            "task_type": "noul",
            "metadata": {"target": "risk_assessment"},
        },
        {
            "instruction": "Avalie risco.",
            "input": "risco alto B",
            "output": "True",
            "task_type": "noul",
            "metadata": {"target": "risk_assessment"},
        },
        {
            "instruction": "Avalie risco.",
            "input": "inofensivo A",
            "output": "False",
            "task_type": "noul",
            "metadata": {"target": "risk_assessment"},
        },
        {
            "instruction": "Avalie risco.",
            "input": "inofensivo B",
            "output": "False",
            "task_type": "noul",
            "metadata": {"target": "risk_assessment"},
        },
    ]
    split = _write_split(tmp_path / "ranking.jsonl", rows)

    def _ranked(state: str) -> tuple[str, float]:
        if state.startswith("risco alto A"):
            return "True", 0.9  # correct
        if state.startswith("risco alto B"):
            return "False", 0.4  # wrong, but ranked below the other positive
        if state.startswith("inofensivo A"):
            return "True", 0.6  # wrong, ranked above a true positive
        return "False", 0.1  # correct

    stats = run_holdout_evaluation(split_path=split, decision_fn=_ranked).engines["decision_fn"]

    # Positives [0.9, 0.4] vs negatives [0.6, 0.1] -> 3 of 4 pairs ordered = 0.75.
    # Ranking by correctness would give [0.9, 0.1] vs [0.4, 0.6] = 0.5 instead.
    assert stats.roc_auc == pytest.approx(0.75)
    assert stats.orientation_warning is None


def test_eval_brier_uses_positive_probability(tmp_path: Path) -> None:
    """ADR-048 §7: Brier scores P(positive) against the label, not against correctness."""
    from corporate_engineer.eval.holdout import run_holdout_evaluation

    rows = [
        {
            "instruction": "Avalie risco.",
            "input": "risco",
            "output": "True",
            "task_type": "noul",
            "metadata": {"target": "risk_assessment"},
        },
        {
            "instruction": "Avalie risco.",
            "input": "seguro",
            "output": "False",
            "task_type": "noul",
            "metadata": {"target": "risk_assessment"},
        },
    ]
    split = _write_split(tmp_path / "brier.jsonl", rows)

    def _confident(state: str) -> tuple[str, float]:
        return ("True", 0.9) if state == "risco" else ("False", 0.1)

    stats = run_holdout_evaluation(split_path=split, decision_fn=_confident).engines["decision_fn"]

    # mean((0.9-1)^2, (0.1-0)^2) = 0.01; scoring against correctness would give 0.41.
    assert stats.brier_score == pytest.approx(0.01)


def test_eval_majority_baseline_has_no_auc_with_constant_confidence(tmp_path: Path) -> None:
    """IMP-0056: constant confidence cannot rank cases, so AUC is undefined (None), not faked."""
    from corporate_engineer.eval.holdout import run_holdout_evaluation

    split = _rich_split(tmp_path)
    report = run_holdout_evaluation(split_path=split, decision_fn=lambda s: ("False", 0.5))

    majority = report.engines["majority_baseline"]
    assert majority.roc_auc is None
    assert majority.orientation_warning is None


def test_eval_concurrent_decisions_are_deterministic(tmp_path: Path) -> None:
    """CHAOS (VULN-001): 8 concurrent evaluations must be deterministic and leak-free."""
    from concurrent.futures import ThreadPoolExecutor

    from corporate_engineer.eval.holdout import run_holdout_evaluation

    split = _rich_split(tmp_path)

    def _score(state: str) -> tuple[str, float]:
        return ("True", 0.8) if "secreta" in state else ("False", 0.7)

    def _run() -> tuple[float, int, float | None]:
        stats = run_holdout_evaluation(split_path=split, decision_fn=_score).engines["decision_fn"]
        return stats.accuracy, stats.correct, stats.roc_auc

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(lambda _: _run(), range(16)))

    assert len(set(results)) == 1, f"non-deterministic concurrent results: {set(results)}"
