"""Abuse-case piloto IMP-0128 (Threat/Abuse-Driven).

Cita THR-IMP-0128-01 e THR-IMP-0128-02 (rastreabilidade) e verifica as mitigacoes.
Ratchet 2026-12-27: orfaos/citacoes/duplicados promovidos para BLOCK.
"""

from __future__ import annotations

from pathlib import Path

from corporate_engineer.models import ContractSeverity
from corporate_engineer.quality.contract_enforcer import ContractEnforcer


def _ws(tmp_path: Path) -> Path:
    spec = tmp_path / "docs" / "specs" / "IMP-0128"
    spec.mkdir(parents=True)
    (spec / "threats.md").write_text(
        "# Threats\n\n- THR-IMP-0128-01: Tampering fora de tests/\n- THR-IMP-0128-02: segredo\n",
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "src").mkdir()
    return tmp_path


def test_thr_imp_0128_01_citation_outside_tests_does_not_count(tmp_path: Path) -> None:
    """THR-IMP-0128-01: citacao em src/ NAO satisfaz rastreabilidade (anti-fraude) -> BLOCK."""
    ws = _ws(tmp_path)
    # "abuso": atacante coloca a citacao so no src, nao em tests
    (ws / "src" / "fake.py").write_text('"""THR-IMP-0128-01 THR-IMP-0128-02"""\n', encoding="utf-8")
    (ws / "tests" / "test_x.py").write_text('"""sem citacao"""\n', encoding="utf-8")
    report = ContractEnforcer(ws).audit(scope="docs")
    thr = [v for v in report.violations if v.contract_id == "threat-traceability"]
    # ambos orfaos porque a "cobertura" estava fora de tests/
    assert any("THR-IMP-0128-01" in v.detail and v.severity == ContractSeverity.BLOCK for v in thr)
    assert any("THR-IMP-0128-02" in v.detail and v.severity == ContractSeverity.BLOCK for v in thr)


def test_thr_imp_0128_02_secret_in_threat_spec_is_blocked(tmp_path: Path) -> None:
    """THR-IMP-0128-02: segredo em threats.md -> BLOCK (mitigacao ativa)."""
    ws = _ws(tmp_path)
    fake_token = "sk-" + "x" * 24
    (ws / "docs" / "specs" / "IMP-0128" / "threats.md").write_text(
        f"# Threats\n\n- THR-IMP-0128-01: x\n- THR-IMP-0128-02: expoe {fake_token}\n",
        encoding="utf-8",
    )
    (ws / "tests" / "test_x.py").write_text(
        '"""THR-IMP-0128-01 THR-IMP-0128-02"""\n', encoding="utf-8"
    )
    report = ContractEnforcer(ws).audit(scope="docs")
    blocks = [
        v
        for v in report.violations
        if v.contract_id == "threat-traceability" and v.severity == ContractSeverity.BLOCK
    ]
    assert blocks
