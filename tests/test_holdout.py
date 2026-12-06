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

from corporate_engineer.mcp.server import _TOOL_SPECS, CorporateEngineerMCPServer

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


def test_eval_holdout_cli_and_mcp_tool(capsys: Any) -> None:
    """CLI eval-holdout runs on the real frozen split; MCP tool is registered read-only."""
    from corporate_engineer.cli.main import main as cli_main

    specs = {spec.name: spec for spec in _TOOL_SPECS}
    assert specs["eval_holdout"].mutating is False

    server = CorporateEngineerMCPServer(workspace_root=REPO_ROOT)
    listed = {tool["name"] for tool in server.list_tools()}
    assert "eval_holdout" in listed

    assert cli_main(["eval-holdout", "--format", "json"]) == 0
    out = capsys.readouterr().out
    payload = json.loads(out[out.index("{") :])
    assert payload["total_cases"] >= 40
    assert "majority_baseline" in payload["engines"]
