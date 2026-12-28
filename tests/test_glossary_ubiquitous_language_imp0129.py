"""Shift-Left TDD (IMP-0129): glossario DDD-lite + checker de drift (WARN)."""

from __future__ import annotations

from pathlib import Path

from corporate_engineer.models import ContractSeverity
from corporate_engineer.quality.contract_enforcer import ContractEnforcer

ROOT = Path(__file__).resolve().parent.parent
_CONTRACT = "glossary-drift"


def _violations(ws: Path) -> list:
    return [
        v for v in ContractEnforcer(ws).audit(scope="docs").violations if v.contract_id == _CONTRACT
    ]


def test_missing_glossary_warns(tmp_path: Path) -> None:
    # workspace without glossary
    (tmp_path / "src" / "corporate_engineer" / "models").mkdir(parents=True)
    violations = _violations(tmp_path)
    assert any(v.severity == ContractSeverity.WARN for v in violations)


def test_glossary_missing_domain_warns(tmp_path: Path) -> None:
    g = tmp_path / "docs" / "standards"
    g.mkdir(parents=True)
    (g / "glossary-ubiquitous-language.md").write_text("# Glossario\n\nso Base\n", encoding="utf-8")
    (tmp_path / "src" / "corporate_engineer" / "models").mkdir(parents=True)
    violations = _violations(tmp_path)
    assert any("RAG" in v.detail and v.severity == ContractSeverity.WARN for v in violations)


def test_forbidden_alias_in_model_name_warns(tmp_path: Path) -> None:
    g = tmp_path / "docs" / "standards"
    g.mkdir(parents=True)
    # glossary complete enough (contains domains)
    domains = [
        "Base",
        "Orchestration",
        "Adversarial",
        "Quality",
        "SystemOne",
        "MCP",
        "Eval",
        "LoRA",
        "Telemetry",
        "RAG",
    ]
    (g / "glossary-ubiquitous-language.md").write_text(
        "# Glossario\n" + " ".join(domains) + "\n| `PipelineDTO` |", encoding="utf-8"
    )
    m = tmp_path / "src" / "corporate_engineer" / "models"
    m.mkdir(parents=True)
    (m / "bad.py").write_text("class PipelineDTO: ...\n", encoding="utf-8")
    violations = _violations(tmp_path)
    assert any(
        "PipelineDTO" in v.detail and v.severity == ContractSeverity.WARN for v in violations
    )


def test_real_repo_glossary_has_no_violations() -> None:
    report = ContractEnforcer(ROOT).audit(scope="docs")
    assert [v for v in report.violations if v.contract_id == _CONTRACT] == []
