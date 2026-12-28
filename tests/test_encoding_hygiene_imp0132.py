"""IMP-0132: encoding hygiene contract (BOM/U+FFFD/mojibake) for canonical docs."""

from __future__ import annotations

from pathlib import Path

from corporate_engineer.models import ContractSeverity
from corporate_engineer.quality.contract_enforcer import ContractEnforcer
from corporate_engineer.quality.traceability_contracts import check_encoding_hygiene

ROOT = Path(__file__).resolve().parent.parent
_CONTRACT = "encoding-hygiene"


def _ws(tmp_path: Path) -> Path:
    (tmp_path / "docs" / "standards").mkdir(parents=True)
    (tmp_path / "docs" / "specs").mkdir(parents=True)
    (tmp_path / "docs" / "adr").mkdir(parents=True)
    (tmp_path / ".agents" / "orchestration").mkdir(parents=True)
    (tmp_path / "state.md").write_text("# ok\n", encoding="utf-8")
    (tmp_path / ".agents" / "orchestration" / "improvement-backlog.md").write_text(
        "# ok\n", encoding="utf-8"
    )
    return tmp_path


def _violations(ws: Path) -> list:
    return [v for v in check_encoding_hygiene(ws) if v.contract_id == _CONTRACT]


def test_clean_docs_pass(tmp_path: Path) -> None:
    ws = _ws(tmp_path)
    (ws / "docs" / "standards" / "x.md").write_text("Texto limpo em UTF-8.\n", encoding="utf-8")
    assert _violations(ws) == []


def test_bom_is_reported(tmp_path: Path) -> None:
    ws = _ws(tmp_path)
    (ws / "docs" / "standards" / "bom.md").write_bytes(b"\xef\xbb\xbf# titulo\n")
    violations = _violations(ws)
    assert any("BOM" in v.detail and v.severity == ContractSeverity.WARN for v in violations)


def test_replacement_char_is_reported(tmp_path: Path) -> None:
    ws = _ws(tmp_path)
    (ws / "docs" / "adr" / "ADR-999-test.md").write_text(
        "texto com \ufffd replacer\n", encoding="utf-8"
    )
    violations = _violations(ws)
    assert any("U+FFFD" in v.detail and v.severity == ContractSeverity.WARN for v in violations)


def test_mojibake_marker_is_reported(tmp_path: Path) -> None:
    ws = _ws(tmp_path)
    # common mojibake marker: "??" (c-cedilla decoded as latin1/cp1252)
    (ws / "docs" / "specs" / "s.md").write_text(
        "configura\u00c3\u00a7\u00c3\u00a3o\n", encoding="utf-8"
    )
    violations = _violations(ws)
    assert any(
        "mojibake" in v.detail.lower() and v.severity == ContractSeverity.WARN for v in violations
    )


def test_non_canonical_file_is_ignored(tmp_path: Path) -> None:
    ws = _ws(tmp_path)
    (ws / "notes.md").write_text("lixo \ufffd fora do escopo\n", encoding="utf-8")
    assert _violations(ws) == []


def test_contract_wired_in_docs_scope(tmp_path: Path) -> None:
    ws = _ws(tmp_path)
    report = ContractEnforcer(ws).audit(scope="docs")
    assert _CONTRACT in report.checked_contracts
