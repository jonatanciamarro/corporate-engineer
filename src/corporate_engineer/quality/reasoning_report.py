"""Reasoning-per-problem artifact/template (IMP-0148).

Deterministic markdown template linked to ticket/ADR/PR/tests. Used to make
technical reasoning reviewable and to support advisory/strict gate checks.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class ReasoningReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    ticket: str
    problem: str
    context: str = ""
    options: tuple[str, ...] = ()
    decision: str = ""
    tradeoffs: tuple[str, ...] = ()
    tests: tuple[str, ...] = ()
    risk: str = "MEDIUM"
    rollback: str = ""
    adr: str = "N/A"
    pr: str = "N/A"


def _norm(value: str, default: str = "N/A") -> str:
    text = " ".join(str(value).split()).strip()
    return text or default


def _items(values: list[str] | tuple[str, ...], default: str) -> tuple[str, ...]:
    cleaned = tuple(_norm(v, "") for v in values if _norm(v, ""))
    return cleaned or (default,)


def build_reasoning_report(
    *,
    ticket: str,
    problem: str,
    context: str = "",
    options: list[str] | tuple[str, ...] = (),
    decision: str = "",
    tradeoffs: list[str] | tuple[str, ...] = (),
    tests: list[str] | tuple[str, ...] = (),
    risk: str = "MEDIUM",
    rollback: str = "",
    adr: str = "N/A",
    pr: str = "N/A",
) -> ReasoningReport:
    return ReasoningReport(
        ticket=_norm(ticket, "N/A"),
        problem=_norm(problem, "Problema nao informado"),
        context=_norm(context, "N/A"),
        options=_items(tuple(options), "N/A"),
        decision=_norm(decision, "N/A"),
        tradeoffs=_items(tuple(tradeoffs), "N/A"),
        tests=_items(tuple(tests), "NAO EXECUTADO"),
        risk=_norm(risk, "MEDIUM").upper(),
        rollback=_norm(rollback, "Reverter commit/PR"),
        adr=_norm(adr, "N/A"),
        pr=_norm(pr, "N/A"),
    )


def render_reasoning_markdown(report: ReasoningReport) -> str:
    lines: list[str] = [
        f"# Raciocinio por Problema — {report.ticket}",
        "",
        f"- Ticket: `{report.ticket}`",
        f"- Risco: `{report.risk}`",
        f"- ADR: `{report.adr}`",
        f"- PR: `{report.pr}`",
        "",
        "## Problema",
        report.problem,
        "",
        "## Hipoteses / contexto",
        report.context,
        "",
        "## Opcoes consideradas",
        *[f"- {o}" for o in report.options],
        "",
        "## Decisao",
        report.decision,
        "",
        "## Trade-offs",
        *[f"- {t}" for t in report.tradeoffs],
        "",
        "## Testes / evidencias",
        *[f"- {t}" for t in report.tests],
        "",
        "## Risco e rollback",
        f"- Risco: {report.risk}",
        f"- Rollback: {report.rollback}",
        "",
    ]
    return "\n".join(lines)


__all__ = ["ReasoningReport", "build_reasoning_report", "render_reasoning_markdown"]
