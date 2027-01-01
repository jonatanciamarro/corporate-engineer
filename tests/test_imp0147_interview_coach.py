from __future__ import annotations

import json

from corporate_engineer.cli.parser import build_parser
from corporate_engineer.orchestrator.interview_coach import (
    build_interview_plan,
    render_interview_plan,
)


def test_build_interview_plan_has_required_sections() -> None:
    plan = build_interview_plan(
        problem="Dado um array, retornar dois indices cuja soma seja alvo",
        level="junior",
        language="python",
    )
    md = render_interview_plan(plan, mode="standard")
    assert "Esclarecer" in md
    assert "Exemplos" in md or "bordas" in md.lower()
    assert "Brute force" in md or "forca bruta" in md.lower()
    assert "Otim" in md
    assert "Invariantes" in md
    assert "Testes" in md
    assert "Complexidade" in md
    assert "pitch de 90s" in md.lower() or "90s" in md
    assert plan.rubric
    dims = {r.dimension.lower() for r in plan.rubric}
    assert "correcao" in "".join(dims)
    assert "comunicacao" in "".join(dims)
    assert "seguranca" in "".join(dims)


def test_hints_are_graduated_and_do_not_give_full_solution() -> None:
    plan = build_interview_plan(problem="Detectar ciclo em lista ligada", level="junior")
    assert len(plan.hints) >= 3
    # hints should be progressively more specific (level labels present)
    joined = "\n".join(f"{h.title} {h.text}".lower() for h in plan.hints)
    assert "nivel 1" in joined
    assert "nivel 2" in joined
    assert "nivel 3" in joined
    assert "def " not in joined
    assert "```" not in joined


def test_pitch_60_90s_present() -> None:
    plan = build_interview_plan(problem="Inverter string", level="senior")
    md = render_interview_plan(plan, mode="standard")
    assert "O que eu diria ao entrevistador" in md
    assert len(plan.pitch_90s.split()) >= 15


def test_levels_change_depth() -> None:
    j = build_interview_plan(problem="Two Sum", level="junior")
    s = build_interview_plan(problem="Two Sum", level="senior")
    assert j.level == "junior"
    assert s.level == "senior"
    # senior should mention trade-offs/complexity more explicitly
    md_s = render_interview_plan(s, mode="detailed")
    assert "trade-off" in md_s.lower() or "tradeoff" in md_s.lower()


def test_cli_interview_coach_json(tmp_path) -> None:
    out = tmp_path / "plan.json"
    parser = build_parser()
    args = parser.parse_args(
        [
            "interview-coach",
            "--problem",
            "Validar parenteses balanceados",
            "--level",
            "junior",
            "--format",
            "json",
            "--output",
            str(out),
        ]
    )
    from corporate_engineer.cli.commands.interview_coach import handle_interview_coach

    assert handle_interview_coach(args) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["problem"]
    assert data["rubric"]
    assert len(data["hints"]) >= 3
