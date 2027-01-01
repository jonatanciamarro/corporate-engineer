from __future__ import annotations

import pytest

from corporate_engineer.cli.commands.staff_brief import handle_staff_brief
from corporate_engineer.cli.parser import build_parser
from corporate_engineer.orchestrator.mentor_layers import (
    MentorGuidance,
    build_guidance_from_brief,
    render_mentor_guidance,
)
from corporate_engineer.orchestrator.staff_mentor import StaffMentorEngine


def _guidance(**overrides: object) -> MentorGuidance:
    base: dict[str, object] = {
        "topic": "Adotar safe-mode em repo legado",
        "simple": "Comece em confirm: destrutivo pede confirmacao humana.",
        "practical": ("Rode data-governance check-action antes de executar o comando.",),
        "detailed": "Confirm equilibra seguranca e adocao gradual; strict bloquearia tudo.",
        "risk_level": "MEDIUM",
        "context": "gate",
    }
    base.update(overrides)
    return MentorGuidance(**base)  # type: ignore[arg-type]


def test_brief_mode_is_short_and_has_no_detailed_section() -> None:
    text = render_mentor_guidance(_guidance(), mode="brief")
    assert "Simples (1 min)" in text
    assert "Pratico (faca isso)" in text
    assert "Detalhado" not in text
    assert "Risco: MEDIUM" in text


def test_standard_mode_includes_detailed() -> None:
    text = render_mentor_guidance(_guidance(), mode="standard")
    assert "Simples (1 min)" in text
    assert "Pratico (faca isso)" in text
    assert "Detalhado (por que/trade-off)" in text


def test_detailed_mode_includes_risk_block_when_change_context_given() -> None:
    guidance = _guidance(
        impact="Afeta apenas a avaliacao pre-execucao.",
        alternative="Bloquear tudo (strict) foi rejeitado por excesso de friccao.",
        rollback="Reverter o commit; config .corp pode ser removido.",
    )
    text = render_mentor_guidance(guidance, mode="detailed")
    assert "Impacto" in text
    assert "Alternativa" in text
    assert "Rollback" in text
    assert "Reverter o commit" in text


def test_brief_snapshot_is_exact() -> None:
    text = render_mentor_guidance(_guidance(), mode="brief")
    expected = (
        "## Orientacao 3 camadas (contexto: gate)\n"
        "\n"
        "**Simples (1 min)**: Comece em confirm: destrutivo pede confirmacao humana.\n"
        "\n"
        "**Pratico (faca isso)**:\n"
        "- Rode data-governance check-action antes de executar o comando.\n"
        "\n"
        "Risco: MEDIUM\n"
    )
    assert text == expected


def test_render_is_deterministic() -> None:
    guidance = _guidance()
    assert render_mentor_guidance(guidance, mode="standard") == render_mentor_guidance(
        guidance, mode="standard"
    )


@pytest.mark.parametrize("context", ["gate", "review", "error"])
def test_context_header_for_gate_review_error(context: str) -> None:
    text = render_mentor_guidance(_guidance(context=context), mode="brief")
    assert f"contexto: {context}" in text


def test_build_guidance_from_brief_uses_report_evidence() -> None:
    engine = StaffMentorEngine(workspace_root=".")
    report = engine.build_brief(topic="Cache de AST", risk_level="LOW")
    guidance = build_guidance_from_brief(
        report, context="review", impact="sem impacto", rollback="reverter"
    )
    assert guidance.topic == "Cache de AST"
    assert guidance.simple
    assert guidance.practical
    text = render_mentor_guidance(guidance, mode="detailed")
    assert "Impacto" in text
    assert "Rollback" in text


def test_cli_staff_brief_brief_flag(capsys: pytest.CaptureFixture[str]) -> None:
    parser = build_parser()
    args = parser.parse_args(["staff-brief", "Cache de AST", "--risk-level", "LOW", "--brief"])
    assert handle_staff_brief(args) == 0
    out = capsys.readouterr().out
    assert "Simples (1 min)" in out
    assert "Detalhado" not in out


def test_cli_staff_brief_detailed_flag_with_change_context(
    capsys: pytest.CaptureFixture[str],
) -> None:
    parser = build_parser()
    args = parser.parse_args(
        [
            "staff-brief",
            "Cache de AST",
            "--risk-level",
            "HIGH",
            "--detailed",
            "--context",
            "gate",
            "--impact",
            "impacto concreto",
            "--alternative",
            "alternativa rejeitada",
            "--rollback",
            "reverter o PR",
        ]
    )
    assert handle_staff_brief(args) == 0
    out = capsys.readouterr().out
    assert "Detalhado (por que/trade-off)" in out
    assert "impacto concreto" in out
    assert "alternativa rejeitada" in out
    assert "reverter o PR" in out
