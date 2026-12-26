"""BDD steps (IMP-0124): comportamento publico do contrato state-size.

Steps finos sobre a API publica `ContractEnforcer.audit` — nunca internals.
Workspace git minimo reproduz o helper de `test_contract_enforcer_auto_pipeline`.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

from pytest import fixture
from pytest_bdd import given, parsers, scenarios, then, when

from corporate_engineer.models import ContractSeverity
from corporate_engineer.quality.contract_enforcer import ContractEnforcer

_FEATURE = Path(__file__).resolve().parent.parent / "features" / "state_size_contract.feature"
scenarios(str(_FEATURE))


def _run_git(args: list[str], cwd: Path) -> None:
    subprocess.run(args, cwd=str(cwd), check=True, capture_output=True, text=True)


def _make_workspace(root: Path, size: int) -> Path:
    _run_git(["git", "init", "-q", "-b", "main"], root)
    _run_git(["git", "config", "user.email", "bdd@test.local"], root)
    _run_git(["git", "config", "user.name", "BDD Test"], root)
    (root / "README.md").write_text("init\n", encoding="utf-8")
    header = "| **Branch Ativa** | `main` | bdd |\n"
    body = (header + "x" * size)[:size]
    (root / "state.md").write_text(body, encoding="utf-8")
    _run_git(["git", "add", "-A"], root)
    _run_git(["git", "commit", "-qm", "chore: init"], root)
    return root


@fixture
def bdd_workspace(tmp_path: Path) -> dict[str, Path]:
    return {"root": tmp_path / "ws"}


@given(parsers.parse("um workspace com state.md de {size:d} bytes"), target_fixture="bdd_workspace")
def workspace_com_state_de_tamanho(size: int, bdd_workspace: dict[str, Path]) -> dict[str, Path]:
    root = bdd_workspace["root"]
    root.mkdir(parents=True)
    _make_workspace(root, size)
    return bdd_workspace


@when("o enforcer roda a auditoria publica", target_fixture="bdd_report")
def roda_auditoria(bdd_workspace: dict[str, Path]) -> object:
    return ContractEnforcer(bdd_workspace["root"]).audit(scope="stop")


@then(parsers.parse('nenhum contrato "{contract_id}" bloqueia'))
def nada_bloqueia(bdd_report: object, contract_id: str) -> None:
    violations = getattr(bdd_report, "violations", [])
    assert not any(
        v.contract_id == contract_id and v.severity == ContractSeverity.BLOCK for v in violations
    )


@then(parsers.parse('o contrato "{contract_id}" bloqueia'))
def contrato_bloqueia(bdd_report: object, contract_id: str) -> None:
    violations = getattr(bdd_report, "violations", [])
    assert any(
        v.contract_id == contract_id and v.severity == ContractSeverity.BLOCK for v in violations
    )
