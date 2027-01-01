from pathlib import Path

from corporate_engineer.models import ContractSeverity
from corporate_engineer.quality.reasoning_report import (
    build_reasoning_report,
    render_reasoning_markdown,
)
from corporate_engineer.quality.traceability_contracts import check_pr_evidence


def test_render_reasoning_markdown_has_required_sections() -> None:
    report = build_reasoning_report(
        ticket="IMP-0148",
        problem="Decisoes se perdem entre sessoes",
        context="Precisamos registrar raciocinio por tarefa/PR",
        options=["So secao no PR", "Arquivo reasoning.md + secao no PR"],
        decision="Template deterministico + gate por risco",
        tradeoffs=["Mais burocracia", "Mais rastreabilidade"],
        tests=["pytest tests/test_imp0148_reasoning_report.py"],
        risk="MEDIUM",
        rollback="Reverter commit/PR",
        adr="N/A",
        pr="N/A",
    )
    md = render_reasoning_markdown(report)
    assert "# Raciocinio por Problema" in md
    assert "IMP-0148" in md
    assert "## Problema" in md
    assert "## Hipoteses / contexto" in md
    assert "## Opcoes consideradas" in md
    assert "## Decisao" in md
    assert "## Trade-offs" in md
    assert "## Testes / evidencias" in md
    assert "## Risco e rollback" in md


def _ws(tmp_path: Path) -> Path:
    (tmp_path / "docs" / "pull_requests").mkdir(parents=True)
    return tmp_path


def _pr_base(risk: str) -> str:
    return f"""# PR
## Identificacao da Demanda
- **Ticket / Issue**: `IMP-9999`
- **Classificacao de Risco**: `{risk}`
## Evidencias de Teste
- RED/GREEN: pytest ... (1 passed)
## Pre-Flight Gate
- ruff OK
"""


def test_pr_evidence_warns_when_med_high_missing_reasoning(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("CORP_ENFORCEMENT_MODE", "advisory")
    ws = _ws(tmp_path)
    (ws / "docs" / "pull_requests" / "PR-CORP-200.md").write_text(
        _pr_base("MEDIUM"), encoding="utf-8"
    )
    violations = [v for v in check_pr_evidence(ws) if v.contract_id == "pr-reasoning"]
    assert violations
    assert all(v.severity == ContractSeverity.WARN for v in violations)


def test_pr_evidence_blocks_when_strict_med_high_missing_reasoning(
    tmp_path: Path, monkeypatch
) -> None:
    monkeypatch.setenv("CORP_ENFORCEMENT_MODE", "strict")
    ws = _ws(tmp_path)
    (ws / "docs" / "pull_requests" / "PR-CORP-201.md").write_text(
        _pr_base("HIGH"), encoding="utf-8"
    )
    violations = [v for v in check_pr_evidence(ws) if v.contract_id == "pr-reasoning"]
    assert violations
    assert all(v.severity == ContractSeverity.BLOCK for v in violations)


def test_pr_evidence_passes_when_reasoning_section_present(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("CORP_ENFORCEMENT_MODE", "strict")
    ws = _ws(tmp_path)
    (ws / "docs" / "pull_requests" / "PR-CORP-202.md").write_text(
        _pr_base("HIGH")
        + """
## Raciocinio
- Problema: bug no parser
- Hipoteses: entrada vazia
- Opcoes: A/B
- Decisao: A
- Trade-off: simples
- Testes: pytest x
- Risco/Rollback: reverter
""",
        encoding="utf-8",
    )
    assert [v for v in check_pr_evidence(ws) if v.contract_id == "pr-reasoning"] == []


def test_pr_evidence_low_risk_does_not_require_reasoning(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setenv("CORP_ENFORCEMENT_MODE", "strict")
    ws = _ws(tmp_path)
    (ws / "docs" / "pull_requests" / "PR-CORP-203.md").write_text(_pr_base("LOW"), encoding="utf-8")
    assert [v for v in check_pr_evidence(ws) if v.contract_id == "pr-reasoning"] == []
