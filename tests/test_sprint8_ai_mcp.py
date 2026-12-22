"""tests/test_sprint8_ai_mcp.py - Shift-Left TDD Suite for Sprint 8.

Covers:
- IMP-0109: ``eval_drift`` and ``calibration_report`` are registered read-only MCP tools.
- IMP-0111: ``eval-holdout --dump-pairs`` writes per-engine (prob, label) JSONL that the
  calibration loader consumes.
"""

from __future__ import annotations

from pathlib import Path

from corporate_engineer.mcp.tool_specs import TOOL_SPECS


def test_eval_drift_and_calibration_are_read_only_mcp_tools() -> None:
    """IMP-0109: both tools are registered and non-mutating."""
    specs = {spec.name: spec for spec in TOOL_SPECS}

    assert {"eval_drift", "calibration_report"} <= set(specs)
    assert specs["eval_drift"].mutating is False
    assert specs["calibration_report"].mutating is False


def test_dump_calibration_pairs_writes_jsonl_consumable_by_loader(tmp_path: Path) -> None:
    """IMP-0111: dumped pairs round-trip through the calibration loader."""
    from corporate_engineer.eval.holdout import dump_calibration_pairs
    from corporate_engineer.system_one.calibration import load_calibration_pairs

    written = dump_calibration_pairs({"onnx": [(0.9, True), (0.2, False)]}, tmp_path / "pairs")

    assert len(written) == 1
    assert written[0].name == "pairs.onnx.jsonl"
    probabilities, labels = load_calibration_pairs(written[0])
    assert probabilities == [0.9, 0.2]
    assert labels == [1, 0]
