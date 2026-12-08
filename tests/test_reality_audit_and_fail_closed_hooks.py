"""Shift-Left TDD: auditoria anti-teatro (Sprint 1 / IMP-0058).

Cobre a rigidez do CapabilityWiringAuditor (evidencia real de teste, nao mera
mencao) e a populacao de orphan_symbols.
"""

from __future__ import annotations

from pathlib import Path

import pytest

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
