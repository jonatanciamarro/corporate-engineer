"""BDD steps (IMP-0152): comportamento publico da matriz de rastreabilidade.

Steps finos sobre a API publica `build_traceability_matrix` (nunca internals).
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import pytest
from pytest_bdd import given, parsers, scenarios, then, when

from corporate_engineer.quality.traceability_matrix import (
    TraceabilityMatrix,
    build_traceability_matrix,
)

_FEATURE = (
    Path(__file__).resolve().parent.parent / "features" / "imp0152_traceability_matrix.feature"
)
scenarios(str(_FEATURE))


@dataclass
class _BddState:
    root: Path
    req_id: str = ""
    matrix: TraceabilityMatrix | None = None


def _write_spec(root: Path, req_id: str, risk: str, *, with_evidence: bool) -> None:
    parts = req_id.split("-")
    ticket = f"{parts[2]}-{parts[3]}"
    spec = root / "docs" / "specs" / ticket
    spec.mkdir(parents=True, exist_ok=True)
    (spec / "requirements.md").write_text(
        f"# {ticket}\n\n- Risco: {risk}\n\n- {req_id}: fluxo coberto\n",
        encoding="utf-8",
    )
    (spec / "design.md").write_text(
        "# Design\n\n- `src/app.py` pydantic dto export cli refiner wiring hook\n",
        encoding="utf-8",
    )
    (spec / "tasks.md").write_text(f"# Tasks\n\n- [x] {req_id}\n", encoding="utf-8")
    src = root / "src" / "app.py"
    src.parent.mkdir(parents=True, exist_ok=True)
    src.write_text("# app\n", encoding="utf-8")
    if with_evidence:
        tests = root / "tests"
        tests.mkdir(parents=True, exist_ok=True)
        (tests / "test_flow.py").write_text(f'"""Cita {req_id}."""\n', encoding="utf-8")
        features = root / "tests" / "features"
        features.mkdir(parents=True, exist_ok=True)
        (features / "flow.feature").write_text(
            f"# language: pt\nFuncionalidade: {ticket}\n\n"
            "  Cenario: fluxo feliz\n    Dado estado\n    Entao ok\n",
            encoding="utf-8",
        )
        prs = root / "docs" / "pull_requests"
        prs.mkdir(parents=True, exist_ok=True)
        (prs / "PR-CORP-900.md").write_text(
            f"# PR-CORP-900 - {ticket}\n\nCita {req_id}.\n", encoding="utf-8"
        )


def _require_matrix(state: _BddState) -> TraceabilityMatrix:
    assert state.matrix is not None
    return state.matrix


@pytest.fixture
def bdd_state(tmp_path: Path) -> _BddState:
    return _BddState(root=tmp_path / "ws")


@given(parsers.parse('um workspace rastreavel com o requisito "{req_id}" de risco MEDIUM'))
def workspace_rastreavel_medium(req_id: str, bdd_state: _BddState) -> None:
    bdd_state.root.mkdir(parents=True, exist_ok=True)
    _write_spec(bdd_state.root, req_id, "MEDIUM", with_evidence=True)
    bdd_state.req_id = req_id


@given(parsers.parse('um workspace com o requisito "{req_id}" de risco MEDIUM sem evidencia'))
def workspace_sem_evidencia_medium(req_id: str, bdd_state: _BddState) -> None:
    bdd_state.root.mkdir(parents=True, exist_ok=True)
    _write_spec(bdd_state.root, req_id, "MEDIUM", with_evidence=False)
    bdd_state.req_id = req_id


@given(parsers.parse('um workspace com o requisito "{req_id}" de risco LOW sem evidencia'))
def workspace_sem_evidencia_low(req_id: str, bdd_state: _BddState) -> None:
    bdd_state.root.mkdir(parents=True, exist_ok=True)
    _write_spec(bdd_state.root, req_id, "LOW", with_evidence=False)
    bdd_state.req_id = req_id


@when("eu gero a matriz de rastreabilidade", target_fixture="bdd_state")
def gera_matriz(bdd_state: _BddState) -> _BddState:
    bdd_state.matrix = build_traceability_matrix(bdd_state.root)
    return bdd_state


@then(parsers.parse('o requisito "{req_id}" fica coberto com testes, cenarios, codigo e PR'))
def requisito_coberto(req_id: str, bdd_state: _BddState) -> None:
    matrix = _require_matrix(bdd_state)
    trace = next(r for r in matrix.requirements if r.req_id == req_id)
    assert trace.tests
    assert trace.scenarios
    assert trace.source_files
    assert trace.pr_refs


@then("a matriz passa")
def matriz_passa(bdd_state: _BddState) -> None:
    assert _require_matrix(bdd_state).passed is True


@then(parsers.parse('a matriz reporta gap para o requisito "{req_id}"'))
def matriz_reporta_gap(req_id: str, bdd_state: _BddState) -> None:
    matrix = _require_matrix(bdd_state)
    assert any(g.req_id == req_id for g in matrix.gaps)


@then("a matriz nao passa")
def matriz_nao_passa(bdd_state: _BddState) -> None:
    assert _require_matrix(bdd_state).passed is False


@then("nenhum gap e reportado")
def nenhum_gap(bdd_state: _BddState) -> None:
    assert _require_matrix(bdd_state).gaps == ()
