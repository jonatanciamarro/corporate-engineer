"""
Shift-Left TDD suite for IMP-0068 / ADR-038:
- Mentor analogy/tips/quiz are derived from the target AST when files are given.
- The static knowledge profile is used only as a labeled fallback
  (`context_source == "template"`).
"""

from __future__ import annotations

from pathlib import Path

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent


def _write_target(tmp_path: Path) -> Path:
    target = tmp_path / "src" / "sample_module.py"
    target.parent.mkdir(parents=True)
    lines = ["class Widget:"]
    for index in range(17):
        lines += [f"    def method_{index}(self):", "        return 1"]
    lines += ["", "def big_orchestrator():"]
    lines += ["    try:", "        pass", "    except Exception:", "        pass"]
    lines += ["    pass"] * 130
    target.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return target


def _engine(tmp_path: Path):
    from corporate_engineer.orchestrator.staff_mentor import StaffMentorEngine

    return StaffMentorEngine(workspace_root=tmp_path)


def test_brief_derives_content_from_target_ast(tmp_path: Path) -> None:
    _write_target(tmp_path)
    report = _engine(tmp_path).build_brief(
        "Decompor o módulo de exemplo",
        risk_level="HIGH",
        target_files=["src/sample_module.py"],
    )

    assert report.context_source == "ast"
    assert report.analogy is not None
    tip_text = " ".join(
        f"{tip.title} {tip.deep_explanation} {tip.production_trick} {tip.pitfall_to_avoid}"
        for tip in report.production_tips
    )
    everything = f"{report.analogy.everyday_analogy} {report.analogy.code_bridge} {tip_text}"
    assert "big_orchestrator" in everything
    assert "Widget" in everything
    assert "except" in everything.lower() or "exce" in everything.lower()
    assert report.quiz_challenge is not None
    assert "sample_module" in report.quiz_challenge.prompt or "big_orchestrator" in (
        report.quiz_challenge.prompt
    )


def test_brief_falls_back_to_labeled_template(tmp_path: Path) -> None:
    report = _engine(tmp_path).build_brief("Arquitetura de contratos", risk_level="HIGH")

    assert report.context_source == "template"
    assert report.analogy is not None
    assert report.analogy.everyday_analogy.strip()
    assert len(report.production_tips) >= 2
    assert report.quiz_challenge is not None


def test_quick_tip_path_is_contextual_too(tmp_path: Path) -> None:
    _write_target(tmp_path)
    report = _engine(tmp_path).build_brief(
        "Ajuste rápido no módulo",
        risk_level="LOW",
        target_files=["src/sample_module.py"],
    )

    assert report.depth.value == "QUICK_TIP"
    assert report.context_source == "ast"
    assert len(report.production_tips) == 1
    assert report.production_tips[0].production_trick.strip()


def test_knowledge_profiles_are_public_and_selectable() -> None:
    from corporate_engineer.orchestrator.mentor_profiles import (
        KnowledgeProfile,
        select_knowledge_profile,
    )

    profile = select_knowledge_profile("concorrência com lock", None)
    assert isinstance(profile, KnowledgeProfile)
    assert select_knowledge_profile("", "mcp").domain == "mcp"


def test_low_risk_without_targets_is_labeled_template(tmp_path: Path) -> None:
    report = _engine(tmp_path).build_brief("Dica operacional", risk_level="LOW")

    assert report.depth.value == "QUICK_TIP"
    assert report.context_source == "template"
    assert len(report.production_tips) == 1
