"""Shift-Left TDD (IMP-0125 / ADR-069): checker ``spec-traceability``.

Cobre REQ-IMP-0125-01 (órfão requisito), REQ-IMP-0125-02 (órfão teste),
REQ-IMP-0125-03 (ID duplicado), REQ-IMP-0125-04 (segredo BLOCK),
REQ-IMP-0125-05 (no-op sem specs), REQ-IMP-0125-06 (caminho absoluto WARN),
REQ-IMP-0125-07 (pilotos reais sem órfãos), REQ-IMP-0125-08 (wiring skills).
Manifesto de citações: REQ-IMP-0124-01, REQ-IMP-0124-02, REQ-IMP-0124-03.
"""

from __future__ import annotations

from pathlib import Path

from corporate_engineer.models import ContractSeverity
from corporate_engineer.quality.contract_enforcer import ContractEnforcer

ROOT = Path(__file__).resolve().parent.parent
_CONTRACT = "spec-traceability"


def _workspace(tmp_path: Path, requirements: str, test_text: str = "") -> Path:
    spec_dir = tmp_path / "docs" / "specs" / "IMP-0125"
    spec_dir.mkdir(parents=True)
    (spec_dir / "requirements.md").write_text(requirements, encoding="utf-8")
    tests_dir = tmp_path / "tests"
    tests_dir.mkdir()
    (tests_dir / "test_citation.py").write_text(test_text, encoding="utf-8")
    return tmp_path


def _spec_violations(workspace: Path) -> list:
    report = ContractEnforcer(workspace).audit(scope="docs")
    return [v for v in report.violations if v.contract_id == _CONTRACT]


def test_requirement_without_test_citation_warns(tmp_path: Path) -> None:
    """REQ-IMP-0125-01: requisito sem citação em teste → WARN."""
    ws = _workspace(tmp_path, "# Requisitos\n\n- REQ-IMP-0125-01: comportamento X\n")
    violations = _spec_violations(ws)
    assert any(
        v.severity == ContractSeverity.WARN and "REQ-IMP-0125-01" in v.detail for v in violations
    )


def test_test_citation_without_requirement_warns(tmp_path: Path) -> None:
    """REQ-IMP-0125-02: teste cita ID inexistente na spec → WARN (e sem BLOCK)."""
    missing = "REQ-IMP-0125-" + "99"
    ws = _workspace(
        tmp_path,
        "# Requisitos\n\n- REQ-IMP-0125-01: comportamento X\n",
        test_text=f'"""Cita {missing} que não existe."""\n',
    )
    violations = _spec_violations(ws)
    assert any(v.severity == ContractSeverity.WARN and missing in v.detail for v in violations)
    assert not any(v.severity == ContractSeverity.BLOCK for v in violations)


def test_duplicate_requirement_id_warns(tmp_path: Path) -> None:
    """REQ-IMP-0125-03: ID repetido na mesma spec → WARN."""
    requirements = "# Requisitos\n\n- REQ-IMP-0125-01: primeiro\n- REQ-IMP-0125-01: duplicado\n"
    ws = _workspace(tmp_path, requirements, test_text='"""REQ-IMP-0125-01"""\n')
    violations = _spec_violations(ws)
    assert any(
        v.severity == ContractSeverity.WARN and "REQ-IMP-0125-01" in v.detail for v in violations
    )


def test_secret_in_spec_blocks(tmp_path: Path) -> None:
    """REQ-IMP-0125-04: segredo dentro da spec → BLOCK."""
    fake_token = "sk-" + "x" * 24
    requirements = f"# Requisitos\n\n- REQ-IMP-0125-01: usa chave {fake_token}\n"
    ws = _workspace(tmp_path, requirements, test_text='"""REQ-IMP-0125-01"""\n')
    violations = _spec_violations(ws)
    assert any(v.severity == ContractSeverity.BLOCK for v in violations)


def test_missing_specs_dir_is_noop(tmp_path: Path) -> None:
    """REQ-IMP-0125-05: sem docs/specs, nenhuma violação spec-traceability."""
    assert _spec_violations(tmp_path) == []


def test_absolute_local_path_in_spec_warns(tmp_path: Path) -> None:
    """REQ-IMP-0125-06: caminho absoluto local na spec → WARN."""
    requirements = "# Requisitos\n\n- REQ-IMP-0125-01: ver C:\\Users\\alguem\\state.md\n"
    ws = _workspace(tmp_path, requirements, test_text='"""REQ-IMP-0125-01"""\n')
    violations = _spec_violations(ws)
    assert any(v.severity == ContractSeverity.WARN for v in violations)


def test_real_repo_pilot_specs_have_no_traceability_violations() -> None:
    """REQ-IMP-0125-07: pilotos IMP-0124/0125 existem e estão sem órfãos."""
    assert (ROOT / "docs" / "specs" / "IMP-0125" / "requirements.md").is_file()
    assert (ROOT / "docs" / "specs" / "IMP-0124" / "requirements.md").is_file()
    report = ContractEnforcer(ROOT).audit(scope="docs")
    assert [v for v in report.violations if v.contract_id == _CONTRACT] == []


def test_skills_wire_sdd_specs() -> None:
    """REQ-IMP-0125-08: corp-pipeline e plan_v2 citam docs/specs."""
    corp = (ROOT / ".agents" / "skills" / "corp-pipeline" / "SKILL.md").read_text(encoding="utf-8")
    plan = (ROOT / ".agents" / "skills" / "plan_v2" / "SKILL.md").read_text(encoding="utf-8")
    assert "docs/specs" in corp
    assert "docs/specs" in plan
