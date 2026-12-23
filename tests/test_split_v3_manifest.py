"""IMP-0122 / ADR-062: the clean holdout v3 is sealed, disjoint and reproducible.

- The v3 file matches its sealed manifest (SHA-256 + row count).
- v3 source groups and contents are disjoint from v1/v2 (no evaluation reuse).
- v3 only comes from commits after the v2 seal.
- The harness runs on v3 with the majority baseline present.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
SPLITS_DIR = WORKSPACE_ROOT / "data" / "repo_splits"
MANIFEST_PATH = SPLITS_DIR / "split_v3_manifest.json"
V1_PATH = SPLITS_DIR / "test.jsonl"
V2_PATH = SPLITS_DIR / "test_v2.jsonl"
V3_PATH = SPLITS_DIR / "test_v3.jsonl"


def _manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rows(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _groups(rows: list[dict]) -> set[str]:
    return {str(row.get("metadata", {}).get("source_group", "")) for row in rows}


def _contents(rows: list[dict]) -> set[tuple[str, str, str]]:
    return {
        (str(row.get("instruction", "")), str(row.get("input", "")), str(row.get("output", "")))
        for row in rows
    }


def test_v3_split_matches_sealed_manifest() -> None:
    manifest = _manifest()
    assert V3_PATH.is_file()
    assert _sha256(V3_PATH) == manifest["combined_sha256"], "v3 corpus drifted from its seal"
    assert len(_rows(V3_PATH)) == manifest["combined_rows"]


def test_v3_is_disjoint_from_v1_and_v2() -> None:
    old_rows = [*_rows(V1_PATH), *_rows(V2_PATH)]
    new_rows = _rows(V3_PATH)

    assert not (_groups(new_rows) & _groups(old_rows)), "v3 reuses a v1/v2 source group"
    assert not (_contents(new_rows) & _contents(old_rows)), "v3 reuses a v1/v2 sample"
    assert _manifest()["overlapping_groups_excluded"] == []


def test_v3_only_uses_commits_after_the_v2_seal() -> None:
    manifest = _manifest()
    assert manifest["cutoff_since"] >= "2026-12-13"
    assert manifest["source_groups"]
    for group in manifest["source_groups"]:
        assert group.startswith("commit:")
    caveat = manifest["caveat"].lower()
    assert "selecao" in caveat or "seleção" in caveat
    assert "mdl" in caveat or "modelo" in caveat


def test_v3_manifest_counts_answerable_cases() -> None:
    answerable = [
        row
        for row in _rows(V3_PATH)
        if row.get("metadata", {}).get("target") in (None, "risk_assessment")
    ]
    assert len(answerable) == _manifest()["answerable_risk_cases"]


def test_harness_runs_on_v3_with_majority_baseline() -> None:
    from corporate_engineer.eval.holdout import run_holdout_evaluation

    report = run_holdout_evaluation(V3_PATH, lambda state: ("True", 0.6), engine_name="const")
    assert report.total_cases == _manifest()["combined_rows"]
    assert "majority_baseline" in report.engines
    assert report.split_sha256 == _manifest()["combined_sha256"]
