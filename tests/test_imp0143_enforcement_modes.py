from __future__ import annotations

import json
from pathlib import Path

import pytest

from corporate_engineer.quality.init_bootstrap import load_enforcement_mode
from corporate_engineer.quality.tool_security_guard import evaluate_tool_security


def test_load_enforcement_mode_default_strict(tmp_path: Path) -> None:
    assert load_enforcement_mode(tmp_path) == "strict"


def test_load_enforcement_mode_reads_config(tmp_path: Path) -> None:
    cfg = tmp_path / ".corp"
    cfg.mkdir()
    (cfg / "config.json").write_text(json.dumps({"mode": "advisory"}), encoding="utf-8")
    assert load_enforcement_mode(tmp_path) == "advisory"


def test_load_enforcement_mode_env_overrides(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    cfg = tmp_path / ".corp"
    cfg.mkdir()
    (cfg / "config.json").write_text(json.dumps({"mode": "advisory"}), encoding="utf-8")
    monkeypatch.setenv("CORP_ENFORCEMENT_MODE", "guarded")
    assert load_enforcement_mode(tmp_path) == "guarded"


def test_load_enforcement_mode_invalid_falls_back_strict(tmp_path: Path) -> None:
    cfg = tmp_path / ".corp"
    cfg.mkdir()
    (cfg / "config.json").write_text(json.dumps({"mode": "yolo"}), encoding="utf-8")
    assert load_enforcement_mode(tmp_path) == "strict"


def test_security_guard_medium_risk_blocked_in_strict(tmp_path: Path) -> None:
    (tmp_path / ".corp").mkdir()
    (tmp_path / ".corp" / "config.json").write_text(
        json.dumps({"mode": "strict"}), encoding="utf-8"
    )
    cmd = "git push " + "--force" + " origin main"
    d = evaluate_tool_security(
        {"toolCall": {"name": "shell", "args": {"CommandLine": cmd}}},
        workspace_root=tmp_path,
    )
    assert d["decision"] == "deny"
    assert d["mode"] == "strict"
    assert d["risk"] == "MEDIUM"


def test_security_guard_medium_risk_allowed_in_advisory(tmp_path: Path) -> None:
    (tmp_path / ".corp").mkdir()
    (tmp_path / ".corp" / "config.json").write_text(
        json.dumps({"mode": "advisory"}), encoding="utf-8"
    )
    cmd = "git push " + "--force" + " origin main"
    d = evaluate_tool_security(
        {"toolCall": {"name": "shell", "args": {"CommandLine": cmd}}},
        workspace_root=tmp_path,
    )
    assert d["decision"] == "allow"
    assert d["mode"] == "advisory"
    assert d["risk"] == "MEDIUM"


def test_security_guard_high_risk_blocked_even_in_advisory(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / ".corp").mkdir()
    (tmp_path / ".corp" / "config.json").write_text(
        json.dumps({"mode": "advisory"}), encoding="utf-8"
    )
    monkeypatch.setenv("CORP_ENFORCEMENT_MODE", "advisory")
    d = evaluate_tool_security(
        {"toolCall": {"name": "shell", "args": {"CommandLine": "rm -rf /"}}},
        workspace_root=tmp_path,
    )
    assert d["decision"] == "deny"
    assert d["risk"] == "HIGH"


def test_security_guard_secret_blocked_even_in_advisory(tmp_path: Path) -> None:
    (tmp_path / ".corp").mkdir()
    (tmp_path / ".corp" / "config.json").write_text(
        json.dumps({"mode": "advisory"}), encoding="utf-8"
    )
    fake = "AKIA" + "IOSFODNN7" + "EXAMPLE"  # constructed to avoid literal secret scanners
    d = evaluate_tool_security(
        {"toolCall": {"name": "write_file", "args": {"Content": f'api_key = "{fake}"'}}},
        workspace_root=tmp_path,
    )
    assert d["decision"] == "deny"
    assert d["risk"] == "HIGH"


def test_security_guard_noop_allows_with_mode(tmp_path: Path) -> None:
    d = evaluate_tool_security(
        {"toolCall": {"name": "shell", "args": {"CommandLine": "echo hi"}}}, workspace_root=tmp_path
    )
    assert d["decision"] == "allow"
    assert d["mode"] == "strict"
