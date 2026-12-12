"""
IMP-0074 follow-up / ADR-062: the larger evaluation corpus v2 is frozen and honest.
- The v2 file matches its sealed manifest (SHA-256 + row count).
- The v1 frozen holdout is untouched.
- v2 is a superset of v1 and declares the contamination caveat.
- The harness runs on v2 with the majority baseline present.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
SPLITS_DIR = WORKSPACE_ROOT / "data" / "repo_splits"
MANIFEST_PATH = SPLITS_DIR / "split_v2_manifest.json"
V2_PATH = SPLITS_DIR / "test_v2.jsonl"
V1_PATH = SPLITS_DIR / "test.jsonl"


def _manifest() -> dict:
    return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _cases(path: Path) -> set[tuple[str, str]]:
    rows = [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]
    return {(row.get("input", ""), row.get("output", "")) for row in rows}


def test_v2_split_matches_sealed_manifest() -> None:
    manifest = _manifest()
    assert V2_PATH.is_file()
    assert _sha256(V2_PATH) == manifest["combined_sha256"], "v2 corpus drifted from its seal"
    assert len(V2_PATH.read_text(encoding="utf-8").splitlines()) == manifest["combined_rows"]


def test_v1_holdout_is_untouched() -> None:
    manifest = _manifest()
    assert _sha256(V1_PATH) == manifest["v1_frozen_sha256"]
    assert manifest["v1_frozen_sha256"].startswith("9ba2f06c"), "v1 frozen holdout changed"


def test_v2_contains_all_v1_cases() -> None:
    assert _cases(V1_PATH) <= _cases(V2_PATH)


def test_manifest_declares_contamination_caveat() -> None:
    caveat = _manifest()["caveat"]
    assert "val.jsonl" in caveat
    assert "ADR-048" in caveat
    assert "holdout comparavel" in caveat or "holdout" in caveat


def test_harness_runs_on_v2_with_majority_baseline() -> None:
    from corporate_engineer.eval.holdout import run_holdout_evaluation

    report = run_holdout_evaluation(V2_PATH, lambda state: ("True", 0.6), engine_name="const")
    assert report.total_cases == 84
    assert "majority_baseline" in report.engines
    assert report.split_sha256 == _manifest()["combined_sha256"]
