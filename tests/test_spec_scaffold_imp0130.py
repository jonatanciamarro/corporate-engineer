"""Tests for IMP-0130 deterministic spec scaffold."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from corporate_engineer.cli.main import main
from corporate_engineer.quality.spec_scaffold import scan_spec_scaffold, write_scaffold_stub

ROOT = Path(__file__).resolve().parent.parent

REQ1 = "REQ-IMP-" + "9999-01"
REQ2 = "REQ-IMP-" + "9999-02"


def _make_spec(tmp_path: Path) -> Path:
    spec = tmp_path / "docs" / "specs" / "IMP-9999"
    spec.mkdir(parents=True)
    (spec / "requirements.md").write_text(
        "# Requisitos\n\n- " + REQ1 + ": primeiro\n- " + REQ2 + ": segundo\n",
        encoding="utf-8",
    )
    (spec / "design.md").write_text(
        "# Design\n\nDTO pydantic export __all__ CLI subcommand refiner wiring hook\n",
        encoding="utf-8",
    )
    (spec / "tasks.md").write_text(
        "# Tasks\n\n- [ ] " + REQ1 + " implementar\n- [ ] reachability\n",
        encoding="utf-8",
    )
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text('"""cita ' + REQ1 + '"""\n', encoding="utf-8")
    return spec


def test_scan_reports_req_citations_and_tasks(tmp_path: Path) -> None:
    spec = _make_spec(tmp_path)
    report = scan_spec_scaffold(spec, tmp_path)

    assert report.imp_id == "IMP-9999"
    by_id = {r.req_id: r for r in report.requirements}
    assert by_id[REQ1].has_test_citation is True
    assert by_id[REQ1].task_covered is True
    assert by_id[REQ2].has_test_citation is False
    assert by_id[REQ2].task_covered is False


def test_scan_builds_elo_checklist(tmp_path: Path) -> None:
    spec = _make_spec(tmp_path)
    report = scan_spec_scaffold(spec, tmp_path)
    elos = {e.elo: e for e in report.elo_checklist}
    assert set(elos) == {
        "pydantic_dto",
        "export_all",
        "cli_subparser",
        "refiner_mapping",
        "wiring_audit",
        "runtime_reachability",
    }
    assert elos["pydantic_dto"].present is True
    assert elos["runtime_reachability"].present is True


def test_scan_warns_missing_files(tmp_path: Path) -> None:
    spec = tmp_path / "docs" / "specs" / "IMP-0001"
    spec.mkdir(parents=True)
    (spec / "requirements.md").write_text("# vazio\n", encoding="utf-8")
    (tmp_path / "tests").mkdir()
    report = scan_spec_scaffold(spec, tmp_path)
    assert "design.md ausente" in report.warnings
    assert "tasks.md ausente" in report.warnings
    assert "nenhum REQ-IMP-XXXX-NN encontrado em requirements.md" in report.warnings


def test_write_scaffold_stub_no_overwrite(tmp_path: Path) -> None:
    spec = _make_spec(tmp_path)
    report = scan_spec_scaffold(spec, tmp_path)
    target = write_scaffold_stub(report, tmp_path)
    assert target.exists()
    content = target.read_text(encoding="utf-8")
    assert REQ1 in content
    assert REQ2 in content
    with pytest.raises(FileExistsError):
        write_scaffold_stub(report, tmp_path)


def test_real_repo_spec_is_scannable() -> None:
    report = scan_spec_scaffold(ROOT / "docs" / "specs" / "IMP-0125", ROOT)
    assert report.imp_id == "IMP-0125"
    assert len(report.requirements) >= 1
    assert any(r.has_test_citation for r in report.requirements)


def test_cli_spec_scaffold_json(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    spec = _make_spec(tmp_path)
    code = main(
        [
            "spec-scaffold",
            "--spec",
            str(spec),
            "--workspace",
            str(tmp_path),
            "--format",
            "json",
        ]
    )
    assert code == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["imp_id"] == "IMP-9999"
    assert len(payload["requirements"]) == 2
