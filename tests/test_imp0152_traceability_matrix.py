"""Shift-Left TDD (IMP-0152 / ADR-077): matriz REQ <-> teste <-> cenario <-> codigo <-> PR.

Requisitos cobertos:
- REQ-IMP-0152-01: matriz deterministica liga REQ a risco, testes, cenarios BDD, codigo e PR.
- REQ-IMP-0152-02: requisito MEDIUM/HIGH sem teste nem cenario falha (gap + CLI 1 + contrato BLOCK); LOW nao bloqueia.
- REQ-IMP-0152-03: CLI `traceability` markdown/json/output com exit 0/1/2.
- REQ-IMP-0152-04: exemplo completo no repositorio (spec IMP-0152 + feature + step defs + testes + PR).
- REQ-IMP-0152-05: wiring nos 6 elos (DTOs, export, CLI, refiner, allowlist, contrato docs/all).
- REQ-IMP-0152-06: saida apenas com paths relativos e sem conteudo de arquivo.

Ameacas:
- THR-IMP-0152-01: citacao fora de tests/ nao satisfaz cobertura.
- THR-IMP-0152-02: saida nao vaza path absoluto nem conteudo de arquivo.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from corporate_engineer.cli.commands.traceability import (
    handle_traceability,
    register_traceability_parser,
)
from corporate_engineer.cli.parser import build_parser
from corporate_engineer.models import ContractSeverity
from corporate_engineer.prompt.refiner import ContextAwarePromptRefiner
from corporate_engineer.quality import (
    RequirementTrace,
    TraceabilityGap,
    TraceabilityMatrix,
    build_traceability_matrix,
    render_traceability_markdown,
)
from corporate_engineer.quality.contract_enforcer import ContractEnforcer
from corporate_engineer.quality.wiring_auditor import DEFAULT_OFFLINE_TOOL_ALLOWLIST

ROOT = Path(__file__).resolve().parent.parent

REQ = "REQ-IMP-" + "9001-01"
REQ2 = "REQ-IMP-" + "9101-01"


def _make_spec(
    root: Path,
    ticket: str = "IMP-9001",
    req_id: str = REQ,
    *,
    risk: str | None = "MEDIUM",
    design_path: str = "src/app.py",
    create_source: bool = True,
) -> Path:
    spec = root / "docs" / "specs" / ticket
    spec.mkdir(parents=True, exist_ok=True)
    risk_line = f"- Risco: {risk}\n" if risk is not None else ""
    (spec / "requirements.md").write_text(
        f"# {ticket}\n\n{risk_line}\n- {req_id}: comportamento esperado\n",
        encoding="utf-8",
    )
    (spec / "design.md").write_text(
        f"# Design\n\n- Modulo: `{design_path}`\n- Wiring/refiner/hook\n",
        encoding="utf-8",
    )
    (spec / "tasks.md").write_text(
        f"# Tasks\n\n- [x] {req_id} implementado em `{design_path}`\n",
        encoding="utf-8",
    )
    if create_source:
        src = root / design_path
        src.parent.mkdir(parents=True, exist_ok=True)
        src.write_text("# src\n", encoding="utf-8")
    return spec


def _add_test_citation(root: Path, req_id: str = REQ, filename: str = "test_demo.py") -> None:
    tests = root / "tests"
    tests.mkdir(parents=True, exist_ok=True)
    (tests / filename).write_text(
        f'"""Cita {req_id} no teste publico."""\n\n\ndef test_demo() -> None:\n    assert True\n',
        encoding="utf-8",
    )


def _add_feature(root: Path, ticket: str = "IMP-9001", scenario: str = "fluxo feliz") -> None:
    features = root / "tests" / "features"
    features.mkdir(parents=True, exist_ok=True)
    (features / "demo.feature").write_text(
        f"# language: pt\nFuncionalidade: Demo {ticket}\n\n"
        f"  Cenario: {scenario}\n    Dado um estado\n    Entao funciona\n",
        encoding="utf-8",
    )


def _add_pr_doc(root: Path, ticket: str = "IMP-9001", req_id: str = REQ) -> Path:
    pr_dir = root / "docs" / "pull_requests"
    pr_dir.mkdir(parents=True, exist_ok=True)
    pr = pr_dir / "PR-CORP-999.md"
    pr.write_text(
        f"# PR-CORP-999 - {ticket}\n\nRastreia {req_id}.\n",
        encoding="utf-8",
    )
    return pr


def test_matrix_links_req_to_tests_scenarios_source_and_pr(tmp_path: Path) -> None:
    _make_spec(tmp_path)
    _add_test_citation(tmp_path)
    _add_feature(tmp_path)
    _add_pr_doc(tmp_path)

    matrix = build_traceability_matrix(tmp_path)

    assert isinstance(matrix, TraceabilityMatrix)
    assert matrix.passed is True
    assert matrix.gaps == ()
    assert matrix.tickets == ("IMP-9001",)
    trace = matrix.requirements[0]
    assert isinstance(trace, RequirementTrace)
    assert trace.req_id == REQ
    assert trace.ticket == "IMP-9001"
    assert trace.risk_level == "MEDIUM"
    assert trace.status == "COVERED"
    assert trace.tests == ("tests/test_demo.py",)
    assert any("fluxo feliz" in s for s in trace.scenarios)
    assert trace.source_files == ("src/app.py",)
    assert trace.pr_refs == ("docs/pull_requests/PR-CORP-999.md",)


def test_medium_req_without_test_or_scenario_fails_matrix(tmp_path: Path) -> None:
    _make_spec(tmp_path)

    matrix = build_traceability_matrix(tmp_path)

    assert matrix.passed is False
    assert len(matrix.gaps) == 1
    gap = matrix.gaps[0]
    assert isinstance(gap, TraceabilityGap)
    assert gap.req_id == REQ
    assert gap.ticket == "IMP-9001"
    assert gap.risk_level == "MEDIUM"
    assert "teste" in gap.reason.lower() or "cenario" in gap.reason.lower()
    assert matrix.requirements[0].status == "GAP"


def test_high_req_without_evidence_fails_matrix(tmp_path: Path) -> None:
    req_high = "REQ-IMP-" + "9201-01"
    _make_spec(tmp_path, ticket="IMP-9201", req_id=req_high, risk="HIGH")

    matrix = build_traceability_matrix(tmp_path)

    assert matrix.passed is False
    assert matrix.gaps[0].req_id == req_high
    assert matrix.gaps[0].risk_level == "HIGH"


def test_medium_req_with_bdd_scenario_only_is_covered(tmp_path: Path) -> None:
    req_bdd = "REQ-IMP-" + "9301-01"
    _make_spec(tmp_path, ticket="IMP-9301", req_id=req_bdd)
    features = tmp_path / "tests" / "features"
    features.mkdir(parents=True, exist_ok=True)
    (features / "only_scenario.feature").write_text(
        "# language: pt\nFuncionalidade: IMP-9301\n\n"
        "  Cenario: coberto por cenario\n    Dado estado\n    Entao ok\n",
        encoding="utf-8",
    )

    matrix = build_traceability_matrix(tmp_path)

    trace = matrix.requirements[0]
    assert trace.tests == ()
    assert trace.scenarios
    assert trace.status == "COVERED"
    assert matrix.passed is True


def test_low_req_without_evidence_does_not_block(tmp_path: Path) -> None:
    _make_spec(tmp_path, risk="LOW")

    matrix = build_traceability_matrix(tmp_path)

    assert matrix.passed is True
    assert matrix.gaps == ()
    assert matrix.requirements[0].status == "NOT_REQUIRED"


def test_spec_without_risk_line_defaults_to_medium(tmp_path: Path) -> None:
    _make_spec(tmp_path, risk=None)

    matrix = build_traceability_matrix(tmp_path)

    assert matrix.requirements[0].risk_level == "MEDIUM"
    assert matrix.passed is False


def test_citation_outside_tests_does_not_satisfy_coverage(tmp_path: Path) -> None:
    """THR-IMP-0152-01: citacao em src/docs nao conta como teste/cenario."""
    spec = _make_spec(tmp_path)
    # Cita o REQ em src/ e em docs/, mas nao em tests/.
    (tmp_path / "src" / "app.py").write_text(f"# {REQ} nao e teste\n", encoding="utf-8")
    (spec / "design.md").write_text(
        f"# Design\n\n- `src/app.py`\n- cita {REQ} apenas em documentacao\n",
        encoding="utf-8",
    )

    matrix = build_traceability_matrix(tmp_path)

    trace = matrix.requirements[0]
    assert trace.tests == ()
    assert trace.scenarios == ()
    assert matrix.passed is False
    assert matrix.gaps[0].req_id == REQ


def test_matrix_output_uses_only_relative_paths_and_no_content(tmp_path: Path) -> None:
    """THR-IMP-0152-02: sem path absoluto e sem conteudo de arquivo na saida."""
    _make_spec(tmp_path)
    secret_marker = "CONTEUDO_SENSIVEL_NAO_DEVE_APARECER"
    _add_test_citation(tmp_path)
    test_file = tmp_path / "tests" / "test_demo.py"
    test_file.write_text(
        test_file.read_text(encoding="utf-8") + f"\n# {secret_marker}\n",
        encoding="utf-8",
    )
    _add_feature(tmp_path)

    matrix = build_traceability_matrix(tmp_path)
    payload = json.dumps(matrix.model_dump(), ensure_ascii=False)
    rendered = render_traceability_markdown(matrix)

    for output in (payload, rendered):
        assert secret_marker not in output
        assert str(tmp_path) not in output
        assert "docs/specs/IMP-9001/requirements.md" in output
        assert "tests/test_demo.py" in output


def test_render_markdown_is_deterministic_and_has_gap_section(tmp_path: Path) -> None:
    _make_spec(tmp_path)
    m1 = build_traceability_matrix(tmp_path)
    m2 = build_traceability_matrix(tmp_path)
    md1 = render_traceability_markdown(m1)
    md2 = render_traceability_markdown(m2)
    assert md1 == md2
    assert "| REQ" in md1
    assert "Gaps" in md1
    assert REQ in md1
    assert "FAIL" in md1


def test_ticket_filter_limits_matrix(tmp_path: Path) -> None:
    _make_spec(tmp_path, ticket="IMP-9001", req_id=REQ)
    _make_spec(tmp_path, ticket="IMP-9101", req_id=REQ2, design_path="src/other.py")
    _add_test_citation(tmp_path, REQ)
    _add_test_citation(tmp_path, REQ2, "test_two.py")

    matrix = build_traceability_matrix(tmp_path, ticket="IMP-9001")

    assert matrix.tickets == ("IMP-9001",)
    assert [r.req_id for r in matrix.requirements] == [REQ]


def test_contract_req_traceability_blocks_gap(tmp_path: Path) -> None:
    _make_spec(tmp_path)

    report = ContractEnforcer(tmp_path).audit(scope="docs")
    violations = [
        v
        for v in report.violations
        if v.contract_id == "req-traceability" and v.severity == ContractSeverity.BLOCK
    ]

    assert "req-traceability" in report.checked_contracts
    assert violations
    assert any(REQ in v.detail for v in violations)


def test_contract_req_traceability_passes_when_covered(tmp_path: Path) -> None:
    _make_spec(tmp_path)
    _add_test_citation(tmp_path)
    _add_feature(tmp_path)

    report = ContractEnforcer(tmp_path).audit(scope="docs")
    violations = [v for v in report.violations if v.contract_id == "req-traceability"]

    assert violations == []


def test_cli_traceability_json_and_output(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _make_spec(tmp_path)
    _add_test_citation(tmp_path)
    _add_feature(tmp_path)
    out = tmp_path / "matrix.json"
    parser = build_parser()
    args = parser.parse_args(
        [
            "traceability",
            "--workspace",
            str(tmp_path),
            "--format",
            "json",
            "--output",
            str(out),
        ]
    )
    assert handle_traceability(args) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["passed"] is True
    assert data["requirements"][0]["req_id"] == REQ
    assert callable(register_traceability_parser)


def test_cli_traceability_gap_returns_one_and_markdown(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    _make_spec(tmp_path)
    parser = build_parser()
    args = parser.parse_args(["traceability", "--workspace", str(tmp_path), "--format", "markdown"])
    code = handle_traceability(args)
    captured = capsys.readouterr().out
    assert code == 1
    assert REQ in captured
    assert "Gaps" in captured


def test_cli_traceability_missing_workspace_returns_two(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    parser = build_parser()
    args = parser.parse_args(["traceability", "--workspace", str(tmp_path / "nao_existe")])
    assert handle_traceability(args) == 2
    assert "traceability" in capsys.readouterr().out.lower()


def test_real_repo_imp0152_example_is_complete() -> None:
    matrix = build_traceability_matrix(ROOT, ticket="IMP-0152")

    assert matrix.passed is True
    assert matrix.gaps == ()
    req_ids = {r.req_id for r in matrix.requirements}
    assert req_ids == {
        "REQ-IMP-0152-01",
        "REQ-IMP-0152-02",
        "REQ-IMP-0152-03",
        "REQ-IMP-0152-04",
        "REQ-IMP-0152-05",
        "REQ-IMP-0152-06",
    }
    for req in matrix.requirements:
        assert req.risk_level == "MEDIUM"
        assert req.tests, f"{req.req_id} sem teste"
        assert req.scenarios, f"{req.req_id} sem cenario BDD"
        assert req.source_files, f"{req.req_id} sem arquivo de codigo"
        assert "docs/pull_requests/PR-CORP-136.md" in req.pr_refs


def test_wiring_six_elos_and_refiner_mapping() -> None:
    parser = build_parser()
    args = parser.parse_args(["traceability", "--workspace", "."])
    assert args.command == "traceability"
    assert callable(register_traceability_parser)

    keywords = ContextAwarePromptRefiner.DOMAIN_KEYWORDS["quality"]["keywords"]
    modules = ContextAwarePromptRefiner.DOMAIN_KEYWORDS["quality"]["modules"]
    assert "traceability" in keywords
    assert "matriz de rastreabilidade" in keywords
    assert "src/corporate_engineer/quality/traceability_matrix.py" in modules
    assert "corporate_engineer.quality.traceability_matrix" in DEFAULT_OFFLINE_TOOL_ALLOWLIST

    report = ContractEnforcer(ROOT).audit(scope="docs")
    assert "req-traceability" in report.checked_contracts
