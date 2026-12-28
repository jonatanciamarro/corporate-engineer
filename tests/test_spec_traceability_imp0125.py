"""Shift-Left TDD (IMP-0125 / ADR-069, calibrado IMP-0127): checker ``spec-traceability``.

Cobre REQ-IMP-0125-01 (?rf?o requisito = BLOCK), REQ-IMP-0125-02 (cita??o inexistente = BLOCK),
REQ-IMP-0125-03 (ID duplicado = BLOCK), REQ-IMP-0125-04 (segredo = BLOCK),
REQ-IMP-0125-05 (no-op sem specs), REQ-IMP-0125-06 (caminho absoluto local = BLOCK),
REQ-IMP-0125-07 (pilotos reais sem ?rf?os), REQ-IMP-0125-08 (wiring skills).
Manifesto de cita??es: REQ-IMP-0124-01, REQ-IMP-0124-02, REQ-IMP-0124-03.

Calibra??o IMP-0127: ?rf?os/cita??es/duplicados/caminho absoluto promovidos de WARN
para BLOCK ap?s 1+ ciclo verde e 0 viola??es no baseline real (ratchet do ADR-069).
O token de segredo ? montado em runtime para n?o acionar o secret scanner.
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


def test_requirement_without_test_citation_blocks(tmp_path: Path) -> None:
    """REQ-IMP-0125-01: requisito sem cita??o em teste ? BLOCK (calibrado IMP-0127)."""
    ws = _workspace(tmp_path, "# Requisitos\n\n- REQ-IMP-0125-01: comportamento X\n")
    violations = _spec_violations(ws)
    matches = [v for v in violations if "REQ-IMP-0125-01" in v.detail]
    assert matches
    assert all(v.severity == ContractSeverity.BLOCK for v in matches)


def test_test_citation_without_requirement_blocks(tmp_path: Path) -> None:
    """REQ-IMP-0125-02: teste cita ID inexistente na spec ? BLOCK (calibrado IMP-0127)."""
    missing = "REQ-IMP-0125-" + "99"
    ws = _workspace(
        tmp_path,
        "# Requisitos\n\n- REQ-IMP-0125-01: comportamento X\n",
        test_text=f'"""Cita {missing} que n?o existe."""\n',
    )
    violations = _spec_violations(ws)
    matches = [v for v in violations if missing in v.detail]
    assert matches
    assert all(v.severity == ContractSeverity.BLOCK for v in matches)


def test_duplicate_requirement_id_blocks(tmp_path: Path) -> None:
    """REQ-IMP-0125-03: ID repetido na mesma spec ? BLOCK (calibrado IMP-0127)."""
    requirements = "# Requisitos\n\n- REQ-IMP-0125-01: primeiro\n- REQ-IMP-0125-01: duplicado\n"
    ws = _workspace(tmp_path, requirements, test_text='"""REQ-IMP-0125-01"""\n')
    violations = _spec_violations(ws)
    matches = [
        v for v in violations if "REQ-IMP-0125-01" in v.detail and "duplicado" in v.detail.lower()
    ]
    assert matches
    assert all(v.severity == ContractSeverity.BLOCK for v in matches)


def test_secret_in_spec_blocks(tmp_path: Path) -> None:
    """REQ-IMP-0125-04: segredo dentro da spec ? BLOCK."""
    fake_token = "sk-" + "x" * 24
    requirements = f"# Requisitos\n\n- REQ-IMP-0125-01: usa chave {fake_token}\n"
    ws = _workspace(tmp_path, requirements, test_text='"""REQ-IMP-0125-01"""\n')
    violations = _spec_violations(ws)
    assert any(v.severity == ContractSeverity.BLOCK for v in violations)


def test_missing_specs_dir_is_noop(tmp_path: Path) -> None:
    """REQ-IMP-0125-05: sem docs/specs, nenhuma viola??o spec-traceability."""
    assert _spec_violations(tmp_path) == []


def test_absolute_local_path_in_spec_blocks(tmp_path: Path) -> None:
    """REQ-IMP-0125-06: caminho absoluto local na spec ? BLOCK (calibrado IMP-0127)."""
    requirements = "# Requisitos\n\n- REQ-IMP-0125-01: ver C:\\Users\\alguem\\state.md\n"
    ws = _workspace(tmp_path, requirements, test_text='"""REQ-IMP-0125-01"""\n')
    violations = _spec_violations(ws)
    matches = [v for v in violations if v.contract_id == _CONTRACT and "C:" in v.detail]
    assert matches
    assert all(v.severity == ContractSeverity.BLOCK for v in matches)


def test_real_repo_pilot_specs_have_no_traceability_violations() -> None:
    """REQ-IMP-0125-07: pilotos IMP-0124/0125 existem e est?o sem ?rf?os."""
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
