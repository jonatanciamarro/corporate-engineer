"""IMP-0135: flaky quarantine policy contract."""

from __future__ import annotations

from pathlib import Path

from corporate_engineer.models import ContractSeverity
from corporate_engineer.quality.contract_enforcer import ContractEnforcer
from corporate_engineer.quality.traceability_contracts import check_flaky_quarantine

ROOT = Path(__file__).resolve().parent.parent
_CONTRACT = "flaky-quarantine"


def _ws(tmp_path: Path) -> Path:
    (tmp_path / "tests").mkdir(parents=True)
    return tmp_path


def _violations(ws: Path) -> list:
    return [v for v in check_flaky_quarantine(ws) if v.contract_id == _CONTRACT]


def test_missing_quarantine_file_warns(tmp_path: Path) -> None:
    ws = _ws(tmp_path)
    violations = _violations(ws)
    assert len(violations) == 1
    assert violations[0].severity == ContractSeverity.WARN


def test_empty_quarantine_passes(tmp_path: Path) -> None:
    ws = _ws(tmp_path)
    (ws / "tests" / "flaky_quarantine.toml").write_text("# empty\n", encoding="utf-8")
    assert _violations(ws) == []


def test_valid_entry_passes(tmp_path: Path) -> None:
    ws = _ws(tmp_path)
    (ws / "tests" / "flaky_quarantine.toml").write_text(
        """
[[quarantine]]
test = "tests/test_x.py::test_flaky"
reason = "intermittent timeout"
owner = "IMP-0135"
expires = "2099-01-01"
""",
        encoding="utf-8",
    )
    assert _violations(ws) == []


def test_expired_entry_warns(tmp_path: Path) -> None:
    ws = _ws(tmp_path)
    (ws / "tests" / "flaky_quarantine.toml").write_text(
        """
[[quarantine]]
test = "tests/test_x.py::test_flaky"
reason = "intermittent timeout"
owner = "IMP-0135"
expires = "2000-01-01"
""",
        encoding="utf-8",
    )
    violations = _violations(ws)
    assert any("expirada" in v.detail.lower() for v in violations)


def test_missing_fields_warn(tmp_path: Path) -> None:
    ws = _ws(tmp_path)
    (ws / "tests" / "flaky_quarantine.toml").write_text(
        """
[[quarantine]]
test = "tests/test_x.py::test_flaky"
""",
        encoding="utf-8",
    )
    violations = _violations(ws)
    assert len(violations) >= 3  # owner, reason, expires


def test_contract_wired_in_docs_scope(tmp_path: Path) -> None:
    ws = _ws(tmp_path)
    (ws / "tests" / "flaky_quarantine.toml").write_text("# empty\n", encoding="utf-8")
    report = ContractEnforcer(ws).audit(scope="docs")
    assert _CONTRACT in report.checked_contracts
