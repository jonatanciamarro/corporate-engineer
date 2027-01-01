from __future__ import annotations

import json
from pathlib import Path

import pytest

from corporate_engineer.cli.commands.init import handle_init, register_init_parser
from corporate_engineer.cli.parser import build_parser
from corporate_engineer.quality.init_bootstrap import bootstrap_repo


def test_bootstrap_dry_run_does_not_create_files(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")
    report = bootstrap_repo(workspace=tmp_path, mode="advisory", dry_run=True, install_hooks=False)

    assert report.dry_run is True
    assert report.mode == "advisory"
    assert report.stack == "python"
    assert not (tmp_path / ".corp").exists()
    assert any(a.path == ".corp/config.json" for a in report.planned_actions)


def test_bootstrap_creates_config_and_baseline(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")
    report = bootstrap_repo(workspace=tmp_path, mode="advisory", dry_run=False, install_hooks=False)

    cfg = tmp_path / ".corp" / "config.json"
    baseline = tmp_path / ".corp" / "baseline.md"
    assert report.dry_run is False
    assert cfg.exists()
    assert baseline.exists()
    data = json.loads(cfg.read_text(encoding="utf-8"))
    assert data["mode"] == "advisory"
    assert data["stack"] == "python"
    assert data["commands"]["test"]
    assert "created" in " ".join(report.actions_taken).lower() or report.actions_taken


def test_bootstrap_is_idempotent_and_keeps_existing_config(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")
    bootstrap_repo(workspace=tmp_path, mode="advisory", dry_run=False, install_hooks=False)
    cfg = tmp_path / ".corp" / "config.json"
    original = cfg.read_text(encoding="utf-8")
    report2 = bootstrap_repo(
        workspace=tmp_path, mode="advisory", dry_run=False, install_hooks=False
    )
    assert cfg.read_text(encoding="utf-8") == original
    assert report2.config_created is False


def test_init_cli_parser_and_handler_json(tmp_path: Path) -> None:
    parser = build_parser()
    args = parser.parse_args(
        [
            "init",
            "--workspace",
            str(tmp_path),
            "--dry-run",
            "--format",
            "json",
            "--no-install-hooks",
        ]
    )
    code = handle_init(args)
    assert code == 0
    assert callable(register_init_parser)


def test_init_cli_text_and_markdown_output(tmp_path: Path, capsys) -> None:
    (tmp_path / "package.json").write_text(
        '{"name":"x","scripts":{"test":"vitest","lint":"eslint ."},"devDependencies":{"typescript":"5.0.0"}}',
        encoding="utf-8",
    )
    (tmp_path / "tsconfig.json").write_text("{}", encoding="utf-8")
    parser = build_parser()
    args = parser.parse_args(
        [
            "init",
            "--workspace",
            str(tmp_path),
            "--dry-run",
            "--format",
            "text",
            "--no-install-hooks",
        ]
    )
    assert handle_init(args) == 0
    out = capsys.readouterr().out
    assert "corp init" in out
    assert "typescript" in out

    args2 = parser.parse_args(
        [
            "init",
            "--workspace",
            str(tmp_path),
            "--dry-run",
            "--format",
            "markdown",
            "--no-install-hooks",
        ]
    )
    assert handle_init(args2) == 0
    out2 = capsys.readouterr().out
    assert "# corp init" in out2
    assert "Planned actions" in out2


def test_init_cli_writes_output_file_json_and_text(tmp_path: Path, capsys) -> None:
    (tmp_path / "go.mod").write_text("module example.com/x\n", encoding="utf-8")
    out_md = tmp_path / "report.md"
    parser = build_parser()
    args = parser.parse_args(
        [
            "init",
            "--workspace",
            str(tmp_path),
            "--dry-run",
            "--format",
            "markdown",
            "--no-install-hooks",
            "--output",
            str(out_md),
        ]
    )
    assert handle_init(args) == 0
    assert out_md.exists()

    out_json = tmp_path / "report.json"
    args2 = parser.parse_args(
        [
            "init",
            "--workspace",
            str(tmp_path),
            "--dry-run",
            "--format",
            "json",
            "--no-install-hooks",
            "--output",
            str(out_json),
        ]
    )
    assert handle_init(args2) == 0
    assert json.loads(out_json.read_text(encoding="utf-8"))["mode"] == "advisory"
    assert "Report written to" in capsys.readouterr().out

    out_txt = tmp_path / "report.txt"
    args3 = parser.parse_args(
        [
            "init",
            "--workspace",
            str(tmp_path),
            "--dry-run",
            "--format",
            "text",
            "--no-install-hooks",
            "--output",
            str(out_txt),
        ]
    )
    assert handle_init(args3) == 0
    assert "corp init" in out_txt.read_text(encoding="utf-8")


def test_bootstrap_invalid_mode_raises(tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        bootstrap_repo(workspace=tmp_path, mode="bad", dry_run=True, install_hooks=False)


def test_bootstrap_no_git_warns_and_detects_generic(tmp_path: Path) -> None:
    report = bootstrap_repo(workspace=tmp_path, mode="advisory", dry_run=False, install_hooks=True)
    assert report.stack == "generic"
    assert report.hooks_installed is False
    assert any("No .git" in w for w in report.warnings)


def test_bootstrap_installs_hooks_when_git_present(tmp_path: Path) -> None:
    (tmp_path / ".git" / "hooks").mkdir(parents=True)
    (tmp_path / "Cargo.toml").write_text("[package]\nname='x'\n", encoding="utf-8")
    report = bootstrap_repo(workspace=tmp_path, mode="guarded", dry_run=False, install_hooks=True)
    assert report.stack == "rust"
    assert report.hooks_installed is True
    assert (tmp_path / ".git" / "hooks" / "pre-push").exists()


def test_bootstrap_detects_node_and_bad_package_json(tmp_path: Path) -> None:
    (tmp_path / "package.json").write_text("{not json", encoding="utf-8")
    report = bootstrap_repo(workspace=tmp_path, mode="advisory", dry_run=True, install_hooks=False)
    assert report.stack == "javascript"
    assert report.planned_actions
