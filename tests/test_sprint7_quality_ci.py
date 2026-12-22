"""tests/test_sprint7_quality_ci.py - Shift-Left TDD Suite for Sprint 7.

Covers:
- IMP-0108: coverage floor ratcheted to the measured baseline and documented.
- IMP-0110: mutation nightly keeps a trend and warns on score drops.
- IMP-0113: 'auto' workers capped on low-RAM machines.
"""

from __future__ import annotations

import tomllib
from pathlib import Path

import pytest

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
MUTATION_YML = WORKSPACE_ROOT / ".github" / "workflows" / "mutation-nightly.yml"
PYPROJECT = WORKSPACE_ROOT / "pyproject.toml"
RUNBOOK = WORKSPACE_ROOT / "docs" / "RUNBOOK.md"


def test_coverage_floor_is_ratcheted_and_documented() -> None:
    """IMP-0108: floor matches the measured baseline (87) and the ratchet rule is documented."""
    config = tomllib.loads(PYPROJECT.read_text(encoding="utf-8"))
    assert config["tool"]["coverage"]["report"]["fail_under"] >= 87

    runbook = RUNBOOK.read_text(encoding="utf-8")
    assert "ratchet" in runbook.lower()
    assert "só sobe" in runbook


def test_mutation_nightly_keeps_trend_and_warns_on_drop() -> None:
    """IMP-0110: the nightly persists the score and warns when it drops > 5 pp."""
    text = MUTATION_YML.read_text(encoding="utf-8")
    assert "actions/cache/restore@v4" in text
    assert "actions/cache/save@v4" in text
    assert "mutation-trend.jsonl" in text
    assert "::warning::Mutation score caiu" in text


def test_workers_auto_capped_on_low_ram(monkeypatch: pytest.MonkeyPatch) -> None:
    """IMP-0113: 'auto' is capped on low-RAM machines and untouched elsewhere."""
    from corporate_engineer.quality import gate

    monkeypatch.setattr(gate, "_total_ram_gb", lambda: 8.0)
    monkeypatch.setattr(gate.os, "cpu_count", lambda: 12)
    assert gate._resolve_worker_count("auto") == "4"
    assert gate._resolve_worker_count("8") == "8"
    assert gate._resolve_worker_count(None) is None

    monkeypatch.setattr(gate, "_total_ram_gb", lambda: 32.0)
    assert gate._resolve_worker_count("auto") == "auto"
