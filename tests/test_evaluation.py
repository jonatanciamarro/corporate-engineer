"""
Shift-Left TDD for IMP-0054 / ADR-046: ``cli/commands/evaluation.py`` contract.
Dedicated suite for the CLI command module (CapabilityWiringAuditor requires
``tests/test_<mod_stem>.py``): parser registration and handler smoke run.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any

import pytest

from corporate_engineer.cli.commands.evaluation import (
    handle_eval_holdout,
    register_eval_holdout_parser,
)

REPO_ROOT = Path(__file__).resolve().parents[1]


def _parse(argv: list[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command")
    register_eval_holdout_parser(subparsers)
    return parser.parse_args(argv)


def test_register_eval_holdout_parser_defaults() -> None:
    """Parser exposes split/workspace/format/engines with corporate defaults."""
    args = _parse(["eval-holdout"])
    assert args.split == "data/repo_splits/test.jsonl"
    assert args.workspace == "."
    assert args.format == "text"
    assert args.engines is None

    scoped = _parse(
        ["eval-holdout", "--split", "data/x.jsonl", "--format", "json", "--engines", "heuristic"]
    )
    assert scoped.split == "data/x.jsonl"
    assert scoped.format == "json"
    assert scoped.engines == "heuristic"


def test_handle_eval_holdout_persists_report(tmp_path: Path, capsys: Any) -> None:
    """The CLI writes the report under data/evals (outside git) and reports the path."""
    args = _parse(
        [
            "eval-holdout",
            "--split",
            str(REPO_ROOT / "data" / "repo_splits" / "test.jsonl"),
            "--workspace",
            str(tmp_path),
        ]
    )
    assert handle_eval_holdout(args) == 0

    captured = capsys.readouterr()
    assert "Relatório" in captured.out
    persisted = list((tmp_path / "data" / "evals").glob("eval_report_*.json"))
    assert len(persisted) == 1
    payload = json.loads(persisted[0].read_text(encoding="utf-8"))
    assert payload["total_cases"] >= 40


@pytest.mark.slow
def test_handle_eval_holdout_runs_on_frozen_split(capsys: Any) -> None:
    """Handler runs the real battery over the repository's frozen split."""
    args = _parse(["eval-holdout", "--workspace", str(REPO_ROOT), "--format", "json"])
    assert handle_eval_holdout(args) == 0

    out = capsys.readouterr().out
    payload = json.loads(out[out.index("{") :])
    assert payload["total_cases"] >= 40
    assert "majority_baseline" in payload["engines"]
