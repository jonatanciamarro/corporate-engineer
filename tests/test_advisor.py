"""Unit tests for `corporate_engineer.cli.commands.advisor` (`gate-advise` & interactive gates)."""

from __future__ import annotations

import builtins
import json
from pathlib import Path

import pytest

from corporate_engineer.cli.commands.advisor import (
    build_interactive_cli_gate_handler,
    handle_gate_advise,
    register_gate_advise_parser,
)
from corporate_engineer.cli.parser import build_parser
from corporate_engineer.models import GateAdvisoryReport, GatePhase, HumanGateAction


def test_register_gate_advise_parser_and_handle_gate_advise_formats(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """`gate-advise` parser and handler must support GATE_1, GATE_2, text/json/markdown and file output."""
    parser = build_parser()
    args_json = parser.parse_args(
        [
            "gate-advise",
            "Avaliar cache SHA-256",
            "--gate",
            "GATE_2",
            "--no-audit-passed",
            "--workspace",
            str(tmp_path),
            "--format",
            "json",
        ]
    )
    assert handle_gate_advise(args_json) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["gate_phase"] == "GATE_2"
    assert payload["recommended_action"] == "DENY"

    out_md = tmp_path / "out" / "gate1.md"
    args_md = parser.parse_args(
        [
            "gate-advise",
            "Avaliar pipeline",
            "--gate",
            "GATE_1",
            "--workspace",
            str(tmp_path),
            "--format",
            "markdown",
            "--output",
            str(out_md),
        ]
    )
    assert handle_gate_advise(args_md) == 0
    assert out_md.is_file()
    assert "frontier-staff-advisor" in out_md.read_text(encoding="utf-8")

    args_text = parser.parse_args(
        [
            "gate-advise",
            "Avaliar cli",
            "--workspace",
            str(tmp_path),
            "--format",
            "text",
        ]
    )
    assert handle_gate_advise(args_text) == 0
    assert "FrontierAdvisor |" in capsys.readouterr().out
    assert callable(register_gate_advise_parser)


def test_build_interactive_cli_gate_handler_confirm_deny_reprompt(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Interactive gate handler must map user input cleanly to CONFIRM, DENY, or REPROMPT."""
    advisory = GateAdvisoryReport(
        gate_phase=GatePhase.GATE_1,
        ticket_id="IMP-0059",
        agency_degree=1,
        recommended_action=HumanGateAction.CONFIRM,
        physics_and_invariants="Invariante OK",
        boring_tech_check="Degrau 0/1",
        decision_t0="Eu executaria no Degrau 1.",
        pareto_summary="Pareto OK",
        falsification_triggers=["Trigger 1"],
        eval_and_redteam_plan="TDD",
        human_prompt_summary="Confirmar?",
    )
    handler = build_interactive_cli_gate_handler()

    inputs = iter(["sim", "nao", "mudar para Degrau 0"])
    monkeypatch.setattr(builtins, "input", lambda _prompt="": next(inputs))

    d1 = handler(advisory)
    assert d1.action == HumanGateAction.CONFIRM

    d2 = handler(advisory)
    assert d2.action == HumanGateAction.DENY

    d3 = handler(advisory)
    assert d3.action == HumanGateAction.REPROMPT
    assert d3.new_prompt == "mudar para Degrau 0"
