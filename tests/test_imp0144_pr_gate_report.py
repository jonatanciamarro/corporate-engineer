from __future__ import annotations

import json
import os
from pathlib import Path

from corporate_engineer.cli.commands.pr_report import handle_pr_report, register_pr_report_parser
from corporate_engineer.cli.parser import build_parser
from corporate_engineer.quality.pr_report import (
    ChangeSummary,
    EvidenceItem,
    build_report,
    collect_changes,
    parse_diff_stat,
    parse_name_status,
    render_markdown,
)

REQUIRED_TOKENS = [
    "O que mudou",
    "Risco",
    "Impacto",
    "Alternativas",
    "Rollback",
    "Proximos passos",
    "Seguranca",
    "NAO EXECUTADO",
]


def test_parse_name_status_groups_changes() -> None:
    sample = "A\tsrc/new.py\nM\tsrc/old.py\nD\tgone.py\nR100\told_name.py\tnew_name.py\n"
    entries = parse_name_status(sample)
    statuses = {(e.status, e.path) for e in entries}
    assert ("A", "src/new.py") in statuses
    assert ("M", "src/old.py") in statuses
    assert ("D", "gone.py") in statuses
    renamed = [e for e in entries if e.status.startswith("R")]
    assert renamed and renamed[0].old_path == "old_name.py"
    assert renamed[0].path == "new_name.py"


def test_parse_diff_stat_trims() -> None:
    assert parse_diff_stat(" 1 file changed\n") == "1 file changed"
    assert parse_diff_stat("") == ""


def test_collect_changes_non_git_dir_is_empty(tmp_path: Path) -> None:
    changes = collect_changes(tmp_path, base="main")
    assert isinstance(changes, ChangeSummary)
    assert changes.files_changed == ()
    assert changes.head == ""


def test_default_report_marks_every_gate_not_executed() -> None:
    report = build_report(title="T", changes=ChangeSummary())
    md = render_markdown(report)
    # Every canonical gate must be explicitly NOT EXECUTED (anti-greenwashing).
    assert md.count("NAO EXECUTADO") >= 8
    for token in REQUIRED_TOKENS:
        assert token in md


def test_supplied_evidence_overrides_only_its_key() -> None:
    ev = [
        EvidenceItem(
            key="unit_tests",
            label="Testes automatizados (pytest)",
            status="PASS",
            command="pytest tests/test_x.py",
            detail="12 passed",
        )
    ]
    report = build_report(title="T", evidence=ev, changes=ChangeSummary())
    md = render_markdown(report)
    assert "12 passed" in md
    assert "pytest tests/test_x.py" in md
    assert "PASS" in md
    # Other gates remain honestly unexecuted.
    assert "NAO EXECUTADO" in md


def test_failed_evidence_is_rendered_not_hidden() -> None:
    ev = [
        EvidenceItem(
            key="ruff",
            label="Lint (ruff check)",
            status="FAIL",
            command="ruff check .",
            detail="3 errors",
        )
    ]
    md = render_markdown(build_report(title="T", evidence=ev, changes=ChangeSummary()))
    assert "FAIL" in md
    assert "3 errors" in md


def test_render_is_deterministic_for_same_input() -> None:
    changes = ChangeSummary(
        base="main", head="feat/x", files_changed=("a.py",), files_modified=("a.py",)
    )
    r1 = build_report(
        title="IMP-0144",
        ticket="IMP-0144",
        summary="resumo",
        risk_level="MEDIUM",
        impact="impacto",
        rollback="reverter",
        next_steps=("abrir PR",),
        alternatives=("opcao A",),
        changes=changes,
    )
    r2 = build_report(
        title="IMP-0144",
        ticket="IMP-0144",
        summary="resumo",
        risk_level="MEDIUM",
        impact="impacto",
        rollback="reverter",
        next_steps=("abrir PR",),
        alternatives=("opcao A",),
        changes=changes,
    )
    assert render_markdown(r1) == render_markdown(r2)


def test_not_tested_section_lists_explicit_and_unrun() -> None:
    report = build_report(
        title="T",
        changes=ChangeSummary(),
        not_tested=("validacao em repo Node real",),
    )
    md = render_markdown(report)
    assert "validacao em repo Node real" in md


def test_cli_pr_report_writes_markdown(tmp_path: Path) -> None:
    out = tmp_path / "PR-X.md"
    parser = build_parser()
    args = parser.parse_args(
        [
            "pr-report",
            "--workspace",
            str(tmp_path),
            "--no-git",
            "--title",
            "PR de teste",
            "--ticket",
            "IMP-0144",
            "--risk",
            "HIGH",
            "--summary",
            "resumo claro",
            "--impact",
            "impacto",
            "--rollback",
            "reverter commit",
            "--next-step",
            "abrir PR",
            "--alternative",
            "nao fazer",
            "--output",
            str(out),
        ]
    )
    assert handle_pr_report(args) == 0
    text = out.read_text(encoding="utf-8")
    assert "PR de teste" in text
    assert "HIGH" in text
    assert "NAO EXECUTADO" in text
    assert callable(register_pr_report_parser)


def test_cli_pr_report_json_with_evidence_file(tmp_path: Path) -> None:
    evidence = [
        {
            "key": "unit_tests",
            "label": "Testes automatizados (pytest)",
            "status": "PASS",
            "command": "pytest",
            "detail": "9 passed",
        }
    ]
    ev_path = tmp_path / "evidence.json"
    ev_path.write_text(json.dumps(evidence), encoding="utf-8")
    out = tmp_path / "report.json"
    parser = build_parser()
    args = parser.parse_args(
        [
            "pr-report",
            "--workspace",
            str(tmp_path),
            "--no-git",
            "--title",
            "T",
            "--evidence-json",
            str(ev_path),
            "--format",
            "json",
            "--output",
            str(out),
        ]
    )
    assert handle_pr_report(args) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["title"] == "T"
    statuses = {e["key"]: e["status"] for e in data["evidence"]}
    assert statuses["unit_tests"] == "PASS"
    assert statuses["mypy"] == "NOT_EXECUTED"


def test_collect_changes_real_git_repo(tmp_path: Path) -> None:
    import subprocess

    def git(*args: str) -> None:
        subprocess.run(
            ["git", *args],
            cwd=str(tmp_path),
            check=True,
            capture_output=True,
            text=True,
            env=os.environ.copy(),
        )

    git("init", "-b", "main")
    git("config", "user.email", "test@example.com")
    git("config", "user.name", "Test")
    (tmp_path / "a.py").write_text("a = 1\n", encoding="utf-8")
    git("add", "a.py")
    git("commit", "-m", "init")
    git("checkout", "-b", "feat/x")
    (tmp_path / "b.py").write_text("b = 2\n", encoding="utf-8")
    (tmp_path / "a.py").write_text("a = 11\n", encoding="utf-8")
    git("add", "a.py", "b.py")
    git("commit", "-m", "change")

    changes = collect_changes(tmp_path, base="main")
    assert changes.head == "feat/x"
    assert "b.py" in changes.files_added
    assert "a.py" in changes.files_modified
    assert changes.files_changed
    assert "a.py" in changes.diffstat or "b.py" in changes.diffstat


def test_cli_bad_evidence_json_returns_error(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    parser = build_parser()
    args = parser.parse_args(
        [
            "pr-report",
            "--workspace",
            str(tmp_path),
            "--no-git",
            "--title",
            "T",
            "--evidence-json",
            str(bad),
        ]
    )
    assert handle_pr_report(args) == 2


def test_template_file_contains_required_sections() -> None:
    template = Path("docs/templates/pr_gate_report_template.md")
    assert template.exists()
    text = template.read_text(encoding="utf-8")
    for token in ("Risco", "Impacto", "Rollback", "NAO EXECUTADO", "Alternativas"):
        assert token in text
