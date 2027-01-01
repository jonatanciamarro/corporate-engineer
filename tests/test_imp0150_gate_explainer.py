from corporate_engineer.quality.gate_explainer import explain_gate_failure, format_gate_explanation


def test_lint_failure_has_unblock_and_command() -> None:
    ex = explain_gate_failure("lint", evidence="ruff check . -> 2 errors")
    md = format_gate_explanation(ex)
    assert "Como destravar" in md
    assert "ruff check --fix ." in md
    assert "Motivo" in md
    assert "Risco" in md
    assert "Evidencia" in md


def test_test_failure_has_unblock_and_command() -> None:
    ex = explain_gate_failure("tests", evidence="1 failed in tests/test_x.py")
    md = format_gate_explanation(ex)
    assert "pytest" in md.lower()
    assert "Como destravar" in md


def test_secret_failure_has_unblock() -> None:
    ex = explain_gate_failure("secret", evidence="Potential secret in config.py")
    md = format_gate_explanation(ex)
    assert "Como destravar" in md
    assert "secret" in md.lower()


def test_wiring_failure_has_command() -> None:
    ex = explain_gate_failure("wiring", evidence="orphan module")
    md = format_gate_explanation(ex)
    assert "audit --wiring" in md


def test_contract_failure_uses_detail_and_has_command() -> None:
    ex = explain_gate_failure(
        "contract", evidence="pr-reasoning missing", detail="PR sem raciocinio"
    )
    md = format_gate_explanation(ex)
    assert "PR sem raciocinio" in md
    assert "Como destravar" in md
    assert "audit --contracts" in md


def test_gate_explain_cli_command(capsys) -> None:
    from corporate_engineer.cli.commands.gate_explain import handle_gate_explain
    from corporate_engineer.cli.parser import build_parser

    parser = build_parser()
    args = parser.parse_args(["gate-explain", "--kind", "lint", "--evidence", "ruff failed"])
    assert handle_gate_explain(args) == 0
    out = capsys.readouterr().out
    assert "Como destravar" in out
    assert "ruff check --fix ." in out
