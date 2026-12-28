from pathlib import Path

from corporate_engineer.models import ContractSeverity
from corporate_engineer.quality.contract_enforcer import ContractEnforcer
from corporate_engineer.quality.traceability_contracts import check_pr_evidence

ROOT = Path(__file__).resolve().parent.parent
_CONTRACT = "pr-evidence"


def _ws(tmp_path: Path) -> Path:
    (tmp_path / "docs" / "pull_requests").mkdir(parents=True)
    return tmp_path


def _violations(ws: Path) -> list:
    return [v for v in check_pr_evidence(ws) if v.contract_id == _CONTRACT]


def test_complete_pr_doc_passes(tmp_path: Path) -> None:
    ws = _ws(tmp_path)
    (ws / "docs" / "pull_requests" / "PR-CORP-200.md").write_text(
        """# PR
## Identificacao da Demanda
- **Ticket / Issue**: `IMP-0133`
- **Classificacao de Risco**: `[x] Baixo`
## Evidencias de Teste
- RED/GREEN: pytest ... (2 passed)
## Pre-Flight Gate
- ruff OK
- mypy OK
""",
        encoding="utf-8",
    )
    assert _violations(ws) == []


def test_missing_evidence_warns(tmp_path: Path) -> None:
    ws = _ws(tmp_path)
    (ws / "docs" / "pull_requests" / "PR-CORP-201.md").write_text(
        "# PR\n\n## Resumo\n\nMudanca simples.\n",
        encoding="utf-8",
    )
    violations = _violations(ws)
    assert violations
    assert all(v.severity == ContractSeverity.WARN for v in violations)


def test_turnover_pr_is_exempt(tmp_path: Path) -> None:
    ws = _ws(tmp_path)
    (ws / "docs" / "pull_requests" / "PR-CORP-202.md").write_text(
        """## Resumo

Turnover pós-merge do `IMP-0126`.

Somente documentação/registro.
""",
        encoding="utf-8",
    )
    assert _violations(ws) == []


def test_contract_wired_in_docs_scope(tmp_path: Path) -> None:
    ws = _ws(tmp_path)
    (ws / "docs" / "pull_requests" / "PR-CORP-200.md").write_text(
        """# PR
- **Classificacao de Risco**: Baixo
## Evidencias de Teste
RED/GREEN pytest ok
## Pre-Flight Gate
ruff ok
""",
        encoding="utf-8",
    )
    report = ContractEnforcer(ws).audit(scope="docs")
    assert _CONTRACT in report.checked_contracts
