"""
Shift-Left TDD suite for IMP-0045 (ADR-038):
Automatic Staff Tech Lead & Mentor Engine (3-Layer Pedagogical Brief, Interview STAR + Follow-ups,
Active Recall Quiz Mode, Adaptive Risk Trigger in PreInvocation/ProactiveAnticipator, CLI, MCP, and .agents/).
"""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest
from pydantic import ValidationError

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent


def test_staff_mentor_dtos_are_frozen_and_anticipation_plan_backwards_compatible() -> None:
    """New Staff Mentor DTOs must be frozen and AnticipationPlan must preserve backwards compatibility."""
    from corporate_engineer.models import (
        AnticipationPlan,
        AnticipationStep,
        InterviewDefenseBlock,
        LaymanAnalogyBlock,
        ProductionTipBlock,
        StaffBriefReport,
        StaffMentorDepth,
        StaffQuizFeedback,
        StaffQuizQuestion,
    )

    analogy = LaymanAnalogyBlock(
        title="Disjuntor Elétrico",
        everyday_analogy="Como um disjuntor que desarma antes de queimar os aparelhos da casa.",
        code_bridge="O CircuitBreaker abre o circuito quando o endpoint SSE falha repetidamente.",
    )
    tip = ProductionTipBlock(
        title="Evite monkeypatch global em os.name",
        deep_explanation="pathlib consulta os.name dinamicamente para instanciar WindowsPath ou PosixPath.",
        production_trick="Injete os_name como parâmetro explícito com default os.name.",
        pitfall_to_avoid="Mutar estado global de módulos da stdlib durante testes paralelos.",
    )
    defense = InterviewDefenseBlock(
        star_narrative="Situação/Tarefa/Ação/Resultado estruturado.",
        chosen_approach="Injeção explícita de dependência na borda da função.",
        rejected_alternative="Monkeypatch global em módulo da stdlib.",
        invariant_protected="Isolamento determinístico cross-platform entre testes.",
        follow_up_questions=[
            "Como escalar isso sem poluir 50 assinaturas?",
            "Qual o impacto em thread-safety?",
        ],
    )
    quiz = StaffQuizQuestion(
        question_id="Q-001",
        prompt="Por que evitar mutação global de os.name?",
        expected_rubric=["isolamento", "pathlib", "efeito colateral"],
        target_level="Senior/Staff",
    )
    feedback = StaffQuizFeedback(
        question_id="Q-001",
        score_out_of_10=9.0,
        passed_staff_bar=True,
        strengths=["Citou isolamento e efeito colateral em bibliotecas globais."],
        gaps_for_staff=[],
        polished_answer="Resposta calibrada para nível Staff.",
    )
    report = StaffBriefReport(
        topic="CircuitBreaker SSE",
        domain="mcp",
        risk_level="HIGH",
        depth=StaffMentorDepth.FULL_STAFF_DOSSIER,
        evidence_summary="1 arquivo analisado",
        analogy=analogy,
        production_tips=[tip],
        interview_defense=defense,
        quiz_challenge=quiz,
    )

    assert feedback.passed_staff_bar is True
    with pytest.raises(ValidationError):
        report.topic = "mutated"  # type: ignore[misc]
    with pytest.raises(ValidationError):
        analogy.title = "mutated"  # type: ignore[misc]

    step1 = AnticipationStep(step_index=1, phase="CONTRACT/TDD", action="Write RED test")
    step2 = AnticipationStep(step_index=2, phase="IMPLEMENT/AUDIT", action="Implement & audit")
    legacy_plan = AnticipationPlan(
        raw_prompt="pytest",
        step_immediate_1=step1,
        step_subsequent_2=step2,
    )
    assert legacy_plan.staff_brief is None
    assert legacy_plan.staff_brief_summary == ""


def test_staff_mentor_engine_low_risk_returns_quick_tip_only(tmp_path: Path) -> None:
    """LOW risk tasks must emit a single concise production tip without noisy full dossier."""
    from corporate_engineer.models import StaffMentorDepth
    from corporate_engineer.orchestrator.staff_mentor import StaffMentorEngine

    engine = StaffMentorEngine(workspace_root=tmp_path)
    report = engine.build_brief(topic="pytest", risk_level="LOW")

    assert report.depth == StaffMentorDepth.QUICK_TIP
    assert report.risk_level == "LOW"
    assert report.analogy is None
    assert report.interview_defense is None
    assert report.quiz_challenge is None
    assert len(report.production_tips) == 1
    assert report.production_tips[0].production_trick.strip() != ""


def test_staff_mentor_engine_medium_high_returns_full_three_layer_dossier(
    tmp_path: Path,
) -> None:
    """MEDIUM/HIGH risk tasks must synthesize Analogy, Production Deep-Dive, STAR Defense, and Quiz."""
    from corporate_engineer.models import StaffMentorDepth
    from corporate_engineer.orchestrator.staff_mentor import StaffMentorEngine

    src_dir = tmp_path / "src" / "sample_pkg"
    src_dir.mkdir(parents=True)
    target = src_dir / "worker_pool.py"
    target.write_text(
        "class WorkerPool:\n"
        "    def run_task(self, timeout: float = 5.0) -> bool:\n"
        "        return timeout > 0\n",
        encoding="utf-8",
    )

    engine = StaffMentorEngine(workspace_root=tmp_path)
    report = engine.build_brief(
        topic="Criar pool de workers com threads, RLock e CircuitBreaker sem timeout",
        risk_level="HIGH",
        target_files=["src/sample_pkg/worker_pool.py"],
    )

    assert report.depth == StaffMentorDepth.FULL_STAFF_DOSSIER
    assert report.analogy is not None
    assert report.analogy.everyday_analogy.strip() != ""
    assert report.analogy.code_bridge.strip() != ""

    assert len(report.production_tips) >= 2
    assert all(
        t.production_trick.strip() and t.pitfall_to_avoid.strip() for t in report.production_tips
    )

    assert report.interview_defense is not None
    assert report.interview_defense.star_narrative.strip() != ""
    assert report.interview_defense.rejected_alternative.strip() != ""
    assert len(report.interview_defense.follow_up_questions) >= 2

    assert report.quiz_challenge is not None
    assert len(report.quiz_challenge.expected_rubric) >= 2

    md = engine.format_markdown(report)
    assert "Analogia" in md
    assert "Macete" in md or "Raio-X" in md
    assert "Entrevista" in md
    assert "Perguntas Venenosas" in md or "Follow-up" in md


def test_staff_mentor_quiz_evaluation_grades_staff_bar_and_identifies_gaps(
    tmp_path: Path,
) -> None:
    """Active Recall Quiz evaluator must grade answers against rubric and provide polished Staff response."""
    from corporate_engineer.orchestrator.staff_mentor import StaffMentorEngine

    engine = StaffMentorEngine(workspace_root=tmp_path)
    report = engine.build_brief(
        topic="Implementar CircuitBreaker e rollback atômico no cliente MCP SSE",
        risk_level="HIGH",
    )
    assert report.quiz_challenge is not None

    weak_feedback = engine.evaluate_quiz_answer(
        report.quiz_challenge, "Porque sim, funciona melhor."
    )
    assert weak_feedback.passed_staff_bar is False
    assert weak_feedback.score_out_of_10 < 7.0
    assert len(weak_feedback.gaps_for_staff) >= 1
    assert weak_feedback.polished_answer.strip() != ""

    rubric_answer = (
        f"Escolhemos essa arquitetura considerando {', '.join(report.quiz_challenge.expected_rubric)} "
        "com foco em trade-off de latência, rollback seguro, blast radius controlado e observabilidade."
    )
    strong_feedback = engine.evaluate_quiz_answer(report.quiz_challenge, rubric_answer)
    assert strong_feedback.passed_staff_bar is True
    assert strong_feedback.score_out_of_10 >= 7.0
    assert len(strong_feedback.strengths) >= 1


def test_chaos_baseline_cancellation(tmp_path: Path) -> None:
    """CHAOS-001: Degenerate inputs (missing files, no .git, blank topic) must degrade gracefully."""
    from corporate_engineer.orchestrator.staff_mentor import StaffMentorEngine

    engine = StaffMentorEngine(workspace_root=tmp_path)
    report = engine.build_brief(
        topic="   ",
        risk_level="MEDIUM",
        target_files=["nonexistent/missing_file.py"],
    )

    assert report.topic != ""
    assert len(report.production_tips) >= 1
    if report.quiz_challenge is not None:
        feedback = engine.evaluate_quiz_answer(report.quiz_challenge, "")
        assert feedback.passed_staff_bar is False
        assert feedback.score_out_of_10 == 0.0


def test_proactive_anticipator_and_preinvocation_auto_attach_staff_brief(
    tmp_path: Path,
) -> None:
    """ProactiveAnticipator and PreInvocation must wire StaffMentorEngine automatically within <= 300 chars."""
    from corporate_engineer.models import StaffMentorDepth
    from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator
    from corporate_engineer.orchestrator.hooks_runner import generate_pre_invocation_hook_output
    from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine
    from corporate_engineer.system_one.router import SystemOneRouter

    anticipator = ProactiveAnticipator(
        workspace_path=tmp_path,
        router=SystemOneRouter(engine=HeuristicDecisionEngine(), workspace_root=tmp_path),
    )

    high_plan = anticipator.anticipate(
        "Criar pool de workers com threads sem controle de lock e endpoint MCP sem timeout"
    )
    assert high_plan.staff_brief is not None
    assert high_plan.staff_brief.depth == StaffMentorDepth.FULL_STAFF_DOSSIER
    assert "MENTOR:FULL" in high_plan.staff_brief_summary

    low_plan = anticipator.anticipate("pytest")
    assert low_plan.staff_brief is not None
    assert low_plan.staff_brief.depth == StaffMentorDepth.QUICK_TIP
    assert "MENTOR:TIP" in low_plan.staff_brief_summary

    turn1 = generate_pre_invocation_hook_output(
        {
            "lastUserInput": "Criar cliente MCP com threads sem controle de lock e chamada sem timeout",
            "invocationNum": 1,
            "workspacePaths": [str(tmp_path)],
        },
        workspace_root=tmp_path,
    )
    sys_msg = turn1["injectSteps"][0]["systemMessage"]["systemMessage"]
    assert len(sys_msg) <= 300
    assert "MENTOR:FULL" in sys_msg

    turn2 = generate_pre_invocation_hook_output(
        {"lastUserInput": "qualquer coisa", "invocationNum": 2},
        workspace_root=tmp_path,
    )
    assert turn2 == {}


def test_cli_staff_brief_and_top_level_exports_and_refiner_domain(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """Auto-wiring 5 links: exports, PromptRefiner domain mapping, and CLI staff-brief command."""
    import corporate_engineer
    import corporate_engineer.orchestrator as orch_pkg
    from corporate_engineer.cli.main import main as cli_main
    from corporate_engineer.prompt.refiner import ContextAwarePromptRefiner

    assert hasattr(corporate_engineer, "StaffMentorEngine")
    assert hasattr(orch_pkg, "StaffMentorEngine")
    assert "mentor" in ContextAwarePromptRefiner.DOMAIN_KEYWORDS
    assert (
        "src/corporate_engineer/orchestrator/staff_mentor.py"
        in ContextAwarePromptRefiner.DOMAIN_KEYWORDS["mentor"]["modules"]
    )

    rc = cli_main(
        [
            "staff-brief",
            "Implementar CircuitBreaker SSE com isolamento de threads",
            "--risk-level",
            "HIGH",
            "--workspace",
            str(tmp_path),
            "--format",
            "json",
        ]
    )
    assert rc == 0
    captured = capsys.readouterr()
    payload = json.loads(captured.out)
    assert payload["depth"] == "FULL_STAFF_DOSSIER"
    assert payload["interview_defense"] is not None

    rc_quiz = cli_main(
        [
            "staff-brief",
            "Implementar CircuitBreaker SSE",
            "--risk-level",
            "HIGH",
            "--workspace",
            str(tmp_path),
            "--quiz-answer",
            "Trade-off de fail-fast para evitar cascata de timeout e blast radius.",
            "--format",
            "json",
        ]
    )
    assert rc_quiz == 0
    quiz_payload = json.loads(capsys.readouterr().out)
    assert "quiz_feedback" in quiz_payload
    assert "score_out_of_10" in quiz_payload["quiz_feedback"]


def test_mcp_server_exposes_read_only_staff_brief_and_blocks_path_traversal(
    tmp_path: Path,
) -> None:
    """MCP server must expose read-only `staff_brief` tool with strict workspace path confinement."""
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer

    sample = tmp_path / "mod.py"
    sample.write_text("def hello() -> str:\n    return 'hi'\n", encoding="utf-8")

    server = CorporateEngineerMCPServer(workspace_root=tmp_path, allow_mutations=False)
    tools = {t["name"]: t for t in server.list_tools()}
    assert "staff_brief" in tools
    assert "staff_brief" in server.get_capabilities().registered_tools
    assert "fix_auto" not in tools

    requests = [
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {
                "name": "staff_brief",
                "arguments": {
                    "topic": "Isolar dependências com Protocol e CircuitBreaker",
                    "risk_level": "HIGH",
                    "target_files": ["mod.py"],
                },
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": "staff_brief",
                "arguments": {
                    "topic": "Teste de invasão",
                    "target_files": ["../../etc/passwd"],
                },
            },
        },
        {
            "jsonrpc": "2.0",
            "id": 3,
            "method": "tools/call",
            "params": {
                "name": "staff_brief",
                "arguments": {"topic": "   "},
            },
        },
    ]
    stdin_buf = io.StringIO("\n".join(json.dumps(r) for r in requests) + "\n")
    stdout_buf = io.StringIO()
    assert server.serve(stdin=stdin_buf, stdout=stdout_buf) == 0

    responses = {
        resp["id"]: resp
        for resp in (
            json.loads(line) for line in stdout_buf.getvalue().splitlines() if line.strip()
        )
    }

    ok_res = responses[1]["result"]
    assert ok_res["isError"] is False
    data = json.loads(ok_res["content"][0]["text"])
    assert data["depth"] == "FULL_STAFF_DOSSIER"
    assert data["analogy"] is not None
    assert data["interview_defense"] is not None

    assert responses[2]["result"]["isError"] is True
    assert responses[3]["result"]["isError"] is True


def test_automatic_staff_mentor_protocol_in_agents_docs() -> None:
    """Always-on rules, corp-pipeline, plan_v2, staff-mentor skill, and persona must exist and integrate."""
    persona = WORKSPACE_ROOT / ".agents" / "agents" / "staff-tech-lead-mentor.md"
    skill = WORKSPACE_ROOT / ".agents" / "skills" / "staff-mentor" / "SKILL.md"
    orchestrator_rule = WORKSPACE_ROOT / ".agents" / "rules" / "corp-pipeline-orchestrator.md"
    pipeline_skill = WORKSPACE_ROOT / ".agents" / "skills" / "corp-pipeline" / "SKILL.md"
    plan_v2_skill = WORKSPACE_ROOT / ".agents" / "skills" / "plan_v2" / "SKILL.md"

    assert persona.is_file()
    assert skill.is_file()
    assert "staff-mentor" in orchestrator_rule.read_text(encoding="utf-8").lower()
    assert "staff-mentor" in pipeline_skill.read_text(encoding="utf-8").lower()
    assert "staff" in plan_v2_skill.read_text(encoding="utf-8").lower()
