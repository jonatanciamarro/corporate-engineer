"""Shift-Left TDD (IMP-0128, calibrado ratchet 2026-12-27): checker threat-traceability (STRIDE -> abuse-case).

Cobre:
- THR sem citacao em teste -> BLOCK (calibrado apos 1 ciclo verde, ratchet spec-traceability).
- Citacao THR inexistente -> BLOCK.
- ID THR duplicado -> BLOCK.
- Sem docs/specs/*/threats.md -> no-op.
- Segredo em threats.md -> BLOCK.
- Piloto real IMP-0128 sem orfaos.
"""

from __future__ import annotations

from pathlib import Path

from corporate_engineer.models import ContractSeverity
from corporate_engineer.quality.contract_enforcer import ContractEnforcer

ROOT = Path(__file__).resolve().parent.parent
_CONTRACT = "threat-traceability"


def _workspace(tmp_path: Path, threats: str, test_text: str = "") -> Path:
    spec_dir = tmp_path / "docs" / "specs" / "IMP-0128"
    spec_dir.mkdir(parents=True)
    (spec_dir / "threats.md").write_text(threats, encoding="utf-8")
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_threat.py").write_text(test_text, encoding="utf-8")
    return tmp_path


def _violations(workspace: Path) -> list:
    report = ContractEnforcer(workspace).audit(scope="docs")
    return [v for v in report.violations if v.contract_id == _CONTRACT]


def test_threat_without_test_citation_blocks(tmp_path: Path) -> None:
    """THR sem citacao em teste -> BLOCK (calibrado ratchet 2026-12-27)."""
    ws = _workspace(tmp_path, "# Threats\n\n- THR-IMP-0128-01: Spoofing - token roubado\n")
    violations = _violations(ws)
    matches = [v for v in violations if "THR-IMP-0128-01" in v.detail]
    assert matches
    assert all(v.severity == ContractSeverity.BLOCK for v in matches)


def test_test_citation_without_threat_blocks(tmp_path: Path) -> None:
    """Citacao THR inexistente -> BLOCK (calibrado ratchet 2026-12-27)."""
    missing = "THR-IMP-0128-" + "99"
    ws = _workspace(
        tmp_path,
        "# Threats\n\n- THR-IMP-0128-01: Spoofing - token roubado\n",
        test_text=f'"""Cita {missing} que nao existe."""\n',
    )
    violations = _violations(ws)
    matches = [v for v in violations if missing in v.detail]
    assert matches
    assert all(v.severity == ContractSeverity.BLOCK for v in matches)


def test_duplicate_threat_id_blocks(tmp_path: Path) -> None:
    """ID THR duplicado na mesma spec -> BLOCK (calibrado ratchet 2026-12-27)."""
    ws = _workspace(
        tmp_path,
        "# Threats\n\n- THR-IMP-0128-01: Spoofing\n- THR-IMP-0128-01: duplicado\n",
        test_text='"""THR-IMP-0128-01"""\n',
    )
    violations = _violations(ws)
    matches = [
        v for v in violations if "THR-IMP-0128-01" in v.detail and "duplicado" in v.detail.lower()
    ]
    assert matches
    assert all(v.severity == ContractSeverity.BLOCK for v in matches)


def test_secret_in_threat_spec_blocks(tmp_path: Path) -> None:
    """Segredo dentro de threats.md -> BLOCK."""
    fake_token = "sk-" + "x" * 24
    ws = _workspace(
        tmp_path,
        f"# Threats\n\n- THR-IMP-0128-01: expoe {fake_token}\n",
        test_text='"""THR-IMP-0128-01"""\n',
    )
    violations = _violations(ws)
    assert any(v.severity == ContractSeverity.BLOCK for v in violations)


def test_missing_threats_is_noop(tmp_path: Path) -> None:
    """Sem threats.md, nenhuma violacao threat-traceability."""
    assert _violations(tmp_path) == []


def test_real_repo_pilot_threat_has_no_orphan() -> None:
    """Piloto IMP-0128 existe e esta sem orfaos."""
    assert (ROOT / "docs" / "specs" / "IMP-0128" / "threats.md").is_file()
    report = ContractEnforcer(ROOT).audit(scope="docs")
    assert [v for v in report.violations if v.contract_id == _CONTRACT] == []
