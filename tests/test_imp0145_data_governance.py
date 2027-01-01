from __future__ import annotations

import json
import logging
from pathlib import Path

import pytest

from corporate_engineer.cli.commands.data_governance import (
    handle_data_governance,
    register_data_governance_parser,
)
from corporate_engineer.cli.parser import build_parser
from corporate_engineer.quality.data_governance import (
    RedactingLogFilter,
    classify_text,
    evaluate_safe_action,
    load_safe_mode,
    redact_text,
)
from corporate_engineer.quality.init_bootstrap import bootstrap_repo


def test_classify_public_text() -> None:
    result = classify_text("apenas um texto publico sem dados sensiveis")
    assert result.classification == "PUBLIC"
    assert result.findings == ()
    assert result.redacted_text.startswith("apenas")


def test_classify_secret_is_secret_and_redacted() -> None:
    fake_key = "AKIA" + "IOSFODNN7" + "EXAMPLE"
    raw = f'aws_key = "{fake_key}"'
    result = classify_text(raw)
    assert result.classification == "SECRET"
    assert result.findings
    assert fake_key not in result.redacted_text
    assert "AKIA" not in result.redacted_text.replace("AKIA****", "")


def test_classify_pii_is_internal_and_masked() -> None:
    raw = "Contato: maria.silva@empresa.com e CPF 123.456.789-09."
    result = classify_text(raw)
    assert result.classification == "INTERNAL"
    kinds = {f.kind for f in result.findings}
    assert "pii" in kinds
    assert "maria.silva@empresa.com" not in result.redacted_text
    assert "123.456.789-09" not in result.redacted_text
    assert "***" in result.redacted_text


def test_redact_text_masks_both_secret_and_pii() -> None:
    fake_key = "ghp_" + "a" * 36
    out = redact_text(f"token {fake_key} email a@b.com")
    assert fake_key not in out
    assert "a@b.com" not in out


def test_log_filter_never_emits_secret_in_clear() -> None:
    fake_key = "AKIA" + "IOSFODNN7" + "EXAMPLE"
    logger = logging.getLogger("imp0145-test-logger")
    logger.handlers.clear()
    logger.setLevel(logging.INFO)
    records: list[logging.LogRecord] = []

    class Capture(logging.Handler):
        def emit(self, record: logging.LogRecord) -> None:
            records.append(record)

    handler = Capture()
    handler.addFilter(RedactingLogFilter())
    logger.addHandler(handler)
    logger.propagate = False
    logger.info("deploy token=%s", fake_key)

    assert records
    rendered = records[0].getMessage()
    assert fake_key not in rendered
    assert "****" in rendered or "REDACTED" in rendered.upper()


def test_safe_action_detects_delete_and_requires_confirmation_by_default() -> None:
    decision = evaluate_safe_action("rm -rf /tmp/imp0145-workspace")
    assert decision.category == "filesystem_delete"
    assert decision.mode == "confirm"
    assert decision.requires_confirmation is True
    assert decision.allowed is False
    assert "confirm" in decision.remediation.lower() or "confirm" in decision.reason.lower()


def test_safe_action_confirm_mode_allows_when_confirmed() -> None:
    decision = evaluate_safe_action("rm -rf /tmp/imp0145-workspace", mode="confirm", confirmed=True)
    assert decision.allowed is True


def test_safe_action_strict_blocks_even_when_confirmed() -> None:
    decision = evaluate_safe_action("rm -rf /tmp/x", mode="strict", confirmed=True)
    assert decision.allowed is False
    assert decision.mode == "strict"


def test_safe_action_advisory_warns_but_allows() -> None:
    decision = evaluate_safe_action("rm -rf /tmp/x", mode="advisory")
    assert decision.allowed is True
    assert decision.mode == "advisory"


@pytest.mark.parametrize(
    "command,category",
    [
        ("DROP TABLE customers;", "database"),
        ("TRUNCATE TABLE orders;", "database"),
        ("DELETE FROM users;", "database"),
        ("alembic downgrade -1", "migration"),
        ("prisma migrate reset --force", "migration"),
        ("terraform destroy -auto-approve", "infra_prod"),
        ("kubectl delete namespace production", "infra_prod"),
    ],
)
def test_safe_action_detects_destructive_categories(command: str, category: str) -> None:
    decision = evaluate_safe_action(command, mode="confirm")
    assert decision.category == category
    assert decision.allowed is False


def test_safe_action_ignores_safe_commands() -> None:
    decision = evaluate_safe_action("pytest -q tests/test_x.py", mode="strict")
    assert decision.category == "none"
    assert decision.allowed is True


def test_load_safe_mode_default_config_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("CORP_SAFE_MODE", raising=False)
    assert load_safe_mode(tmp_path) == "confirm"

    cfg = tmp_path / ".corp"
    cfg.mkdir()
    (cfg / "config.json").write_text(json.dumps({"safe_mode": "strict"}), encoding="utf-8")
    assert load_safe_mode(tmp_path) == "strict"

    monkeypatch.setenv("CORP_SAFE_MODE", "advisory")
    assert load_safe_mode(tmp_path) == "advisory"

    monkeypatch.setenv("CORP_SAFE_MODE", "bogus")
    assert load_safe_mode(tmp_path) == "confirm"


def test_bootstrap_writes_data_policy_and_safe_mode(tmp_path: Path) -> None:
    (tmp_path / "pyproject.toml").write_text("[project]\nname='x'\n", encoding="utf-8")
    bootstrap_repo(workspace=tmp_path, dry_run=False, install_hooks=False)
    data = json.loads((tmp_path / ".corp" / "config.json").read_text(encoding="utf-8"))
    assert data["safe_mode"] == "confirm"
    assert data["data_policy"]["redact_logs"] is True
    assert data["data_policy"]["block_secrets"] is True


def test_cli_data_governance_scan_and_redact(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    parser = build_parser()
    args = parser.parse_args(
        [
            "data-governance",
            "--action",
            "scan",
            "--text",
            "email a@b.com",
            "--format",
            "json",
        ]
    )
    assert handle_data_governance(args) == 0
    out = capsys.readouterr().out
    assert "INTERNAL" in out

    args2 = parser.parse_args(["data-governance", "--action", "redact", "--text", "email a@b.com"])
    assert handle_data_governance(args2) == 0
    out2 = capsys.readouterr().out
    assert "a@b.com" not in out2
    assert callable(register_data_governance_parser)


def test_cli_check_action_exit_codes(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    parser = build_parser()
    blocked = parser.parse_args(
        [
            "data-governance",
            "--action",
            "check-action",
            "--command",
            "DROP TABLE x;",
            "--workspace",
            str(tmp_path),
        ]
    )
    assert handle_data_governance(blocked) == 3
    payload = json.loads(capsys.readouterr().out)
    assert payload["allowed"] is False

    allowed = parser.parse_args(
        [
            "data-governance",
            "--action",
            "check-action",
            "--command",
            "pytest -q",
            "--workspace",
            str(tmp_path),
        ]
    )
    assert handle_data_governance(allowed) == 0


def test_runbook_documents_data_policy() -> None:
    text = Path("docs/RUNBOOK.md").read_text(encoding="utf-8")
    assert "IMP-0145" in text
    low = text.lower()
    assert "safe-mode" in low or "safe mode" in low
    assert "classifica" in low or "reda" in low or "mascar" in low
