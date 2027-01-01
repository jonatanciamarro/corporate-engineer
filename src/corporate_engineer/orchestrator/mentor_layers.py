"""Canonical 3-layer mentor guidance template (IMP-0146).

One deterministic format for gate, review and error guidance::

    ## Orientacao 3 camadas (contexto: gate)

    **Simples (1 min)**: ...
    **Pratico (faca isso)**: ...
    **Detalhado (por que/trade-off)**: ...        (standard/detailed only)
    Risco: MEDIUM                                  (+ Impacto/Alternativa/Rollback
                                                  when a change context is given)

Modes:
- ``brief``    short by default (mitigates verbosity): Simples + Pratico + Risco.
- ``standard`` adds a one-paragraph Detalhado section.
- ``detailed`` adds Detalhado and always renders the change-risk block
  (Impacto/Alternativa/Rollback), with explicit placeholders when absent.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

MentorMode = Literal["brief", "standard", "detailed"]
MentorContext = Literal["gate", "review", "error", "general"]

_CONTEXTS: frozenset[str] = frozenset({"gate", "review", "error", "general"})
_MODES: frozenset[str] = frozenset({"brief", "standard", "detailed"})


class MentorGuidance(BaseModel):
    """Structured 3-layer guidance (IMP-0146)."""

    model_config = ConfigDict(frozen=True)

    topic: str
    simple: str
    practical: tuple[str, ...] = ()
    detailed: str = ""
    risk_level: str = "MEDIUM"
    context: MentorContext = "general"
    impact: str = ""
    alternative: str = ""
    rollback: str = ""


def _first_line(text: str, limit: int = 220) -> str:
    clean = " ".join(str(text).split()).strip()
    return clean[:limit]


def build_guidance_from_brief(
    report: Any,
    *,
    context: str = "general",
    impact: str = "",
    alternative: str = "",
    rollback: str = "",
) -> MentorGuidance:
    """Derive 3-layer guidance from a ``StaffBriefReport`` (duck-typed)."""
    ctx = context if context in _CONTEXTS else "general"
    evidence = _first_line(getattr(report, "evidence_summary", "") or "")
    topic = str(getattr(report, "topic", "") or "tema atual")

    simple = evidence or f"Tema: {topic}."

    tips = list(getattr(report, "production_tips", []) or [])
    practical = tuple(
        f"{getattr(tip, 'title', '')} — {getattr(tip, 'production_trick', '')}".strip(" —")
        for tip in tips[:2]
    )
    if not practical:
        practical = ("Revise o brief completo com --detailed antes de decidir.",)

    defense = getattr(report, "interview_defense", None)
    if defense is not None:
        detailed = (
            f"Abordagem escolhida: {getattr(defense, 'chosen_approach', '')}. "
            f"Alternativa rejeitada: {getattr(defense, 'rejected_alternative', '')}. "
            f"Invariante protegida: {getattr(defense, 'invariant_protected', '')}."
        )
    else:
        analogy = getattr(report, "analogy", None)
        if analogy is not None:
            detailed = (
                f"{getattr(analogy, 'everyday_analogy', '')} "
                f"Ponte para o codigo: {getattr(analogy, 'code_bridge', '')}"
            )
        else:
            detailed = evidence

    return MentorGuidance(
        topic=topic,
        simple=simple,
        practical=practical,
        detailed=_first_line(detailed, limit=600),
        risk_level=str(getattr(report, "risk_level", "MEDIUM") or "MEDIUM").upper(),
        context=ctx,  # type: ignore[arg-type]
        impact=impact,
        alternative=alternative,
        rollback=rollback,
    )


def _risk_block(guidance: MentorGuidance, *, always: bool) -> list[str]:
    has_change_context = bool(guidance.impact or guidance.alternative or guidance.rollback)
    if not has_change_context and not always:
        return []
    lines = [
        f"**Risco**: {guidance.risk_level}",
        f"**Impacto**: {guidance.impact or '_Nao informado._'}",
        f"**Alternativa**: {guidance.alternative or '_Nao informada._'}",
        f"**Rollback**: {guidance.rollback or '_Nao informado._'}",
    ]
    return lines


def render_mentor_guidance(guidance: MentorGuidance, *, mode: MentorMode | str = "standard") -> str:
    """Render guidance deterministically in brief/standard/detailed mode."""
    active = mode if mode in _MODES else "standard"
    lines: list[str] = [
        f"## Orientacao 3 camadas (contexto: {guidance.context})",
        "",
        f"**Simples (1 min)**: {guidance.simple}",
        "",
        "**Pratico (faca isso)**:",
    ]
    practical: Sequence[str] = guidance.practical or ("Sem acao pratica registrada.",)
    lines.extend(f"- {item}" for item in practical)

    if active == "brief":
        lines += ["", f"Risco: {guidance.risk_level}", ""]
        return "\n".join(lines)

    lines += [
        "",
        f"**Detalhado (por que/trade-off)**: {guidance.detailed or '_Nao informado._'}",
        "",
    ]
    lines += _risk_block(guidance, always=(active == "detailed"))
    if lines[-1] != "":
        lines.append("")
    return "\n".join(lines)


__all__ = [
    "MentorGuidance",
    "build_guidance_from_brief",
    "render_mentor_guidance",
]
