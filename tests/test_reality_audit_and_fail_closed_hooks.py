"""Shift-Left TDD: auditoria anti-teatro (Sprint 1 / IMP-0058).

Cobre a rigidez do CapabilityWiringAuditor (evidencia real de teste, nao mera
mencao) e a populacao de orphan_symbols.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent


def _make_workspace(tmp_path: Path, test_source: str) -> Path:
    package = tmp_path / "src" / "corporate_engineer"
    package.mkdir(parents=True)
    (package / "__init__.py").write_text(
        '__all__ = ["alpha"]\nfrom .foo import alpha\n', encoding="utf-8"
    )
    (package / "foo.py").write_text("def alpha() -> int:\n    return 1\n", encoding="utf-8")
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test_foo.py").write_text(test_source, encoding="utf-8")
    return tmp_path


def _audit(workspace: Path, monkeypatch: pytest.MonkeyPatch):
    from corporate_engineer.quality.wiring_auditor import CapabilityWiringAuditor

    auditor = CapabilityWiringAuditor(workspace_root=workspace)
    monkeypatch.setattr(auditor, "_audit_cli_command_wiring", lambda: ([], []))
    monkeypatch.setattr(auditor, "_audit_refiner_domain_keywords", lambda: ([], []))
    return auditor.audit()


def test_wiring_requires_real_test_reference_not_just_test_defs(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A file named test_foo.py with a test def but no import must NOT count as coverage."""
    workspace = _make_workspace(tmp_path, "def test_placeholder():\n    assert True\n")
    report = _audit(workspace, monkeypatch)
    assert "src/corporate_engineer/foo.py" in report.missing_test_modules


def test_wiring_accepts_imported_module(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    workspace = _make_workspace(
        tmp_path,
        "from corporate_engineer.foo import alpha\n\ndef test_alpha():\n    assert alpha() == 1\n",
    )
    report = _audit(workspace, monkeypatch)
    assert "src/corporate_engineer/foo.py" not in report.missing_test_modules


def test_wiring_populates_orphan_symbols(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    """Exported symbols never referenced by any test must surface as orphans."""
    workspace = _make_workspace(tmp_path, "def test_placeholder():\n    assert True\n")
    report = _audit(workspace, monkeypatch)
    assert any("foo.py:alpha" in orphan for orphan in report.orphan_symbols)


# --- RealityAuditEngine & wiring ---------------------------------------------


def test_reality_audit_contracts_frozen() -> None:
    from corporate_engineer.models import (
        RealityAuditReport,
        RealityCheckResult,
        RealityClassification,
        RealityProbeStatus,
    )

    check = RealityCheckResult(
        probe_id="p",
        harness="all",
        capability="c",
        status=RealityProbeStatus.PASS,
        classification=RealityClassification.REAL_ENFORCED,
    )
    with pytest.raises(ValidationError):
        check.status = RealityProbeStatus.FAIL  # type: ignore[misc]

    report = RealityAuditReport(workspace_root=".", passed=True, checks=[check])
    assert report.checks[0].probe_id == "p"


def test_reality_audit_real_workspace_passes() -> None:
    from corporate_engineer.quality.reality_auditor import RealityAuditEngine

    report = RealityAuditEngine(workspace_root=WORKSPACE_ROOT).run()
    not_passing = [
        (c.probe_id, c.status.value, c.detail) for c in report.checks if c.status.value != "PASS"
    ]
    assert report.passed, not_passing
    assert report.classification_counts.get("REAL_ENFORCED", 0) >= 5
    assert report.classification_counts.get("DETERMINISTIC_PROXY", 0) >= 1
    assert report.cosmetic_capabilities == []


def test_reality_audit_flags_empty_workspace(tmp_path: Path) -> None:
    from corporate_engineer.quality.reality_auditor import RealityAuditEngine

    report = RealityAuditEngine(workspace_root=tmp_path).run()
    assert report.passed is False
    failed = {c.probe_id for c in report.checks if c.status.value == "FAIL"}
    assert "harness_opencode" in failed
    assert "stop_turnover_gate" in failed
    assert "lifecycle hooks" in report.cosmetic_capabilities


def test_reality_audit_cli_and_mcp_wiring() -> None:
    from corporate_engineer.cli.parser import build_parser
    from corporate_engineer.mcp.server import _TOOL_SPECS

    args = build_parser().parse_args(["audit", "--reality"])
    assert args.reality is True
    spec = next(s for s in _TOOL_SPECS if s.name == "reality_audit")
    assert spec.mutating is False


def test_prompt_refiner_maps_reality_domain() -> None:
    from corporate_engineer.prompt.refiner import ContextAwarePromptRefiner

    domain = ContextAwarePromptRefiner.DOMAIN_KEYWORDS["reality"]
    assert "src/corporate_engineer/quality/reality_auditor.py" in domain["modules"]


def test_chaos_001_concurrent_reality_audit_is_thread_safe() -> None:
    """CHAOS-001: 8 concurrent audits must not corrupt shared state."""
    import concurrent.futures

    from corporate_engineer.quality.reality_auditor import RealityAuditEngine

    engine = RealityAuditEngine(workspace_root=WORKSPACE_ROOT)
    with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
        reports = list(pool.map(lambda _: engine.run(), range(8)))

    assert all(report.passed for report in reports)
    assert all(report.classification_counts.get("REAL_ENFORCED", 0) >= 5 for report in reports)
    assert all(report.cosmetic_capabilities == [] for report in reports)
