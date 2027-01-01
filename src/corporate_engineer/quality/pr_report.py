"""Deterministic PR/Gate report builder (IMP-0144).

The report is rendered only from:
- real git change metadata (read-only), and
- evidence items explicitly supplied by the engineer/CI.

Any gate without supplied evidence is rendered as ``NAO EXECUTADO`` so the
report can never claim a check passed when it did not run (anti-greenwashing).
"""

from __future__ import annotations

import json
import subprocess
from collections.abc import Sequence
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

EvidenceStatus = Literal["PASS", "FAIL", "NOT_EXECUTED", "SKIPPED"]
RiskLevel = Literal["LOW", "MEDIUM", "HIGH"]

# Canonical delivery gates. Every one of these appears in the report; missing
# evidence is shown honestly as NAO EXECUTADO.
EVIDENCE_SPECS: tuple[tuple[str, str, str], ...] = (
    ("unit_tests", "Testes automatizados (pytest)", "pytest"),
    ("targeted_tests", "Testes do ticket (alvo)", "pytest tests/test_<ticket>.py"),
    ("ruff", "Lint (ruff check)", "ruff check ."),
    ("ruff_format", "Format (ruff format --check)", "ruff format --check ."),
    ("mypy", "Tipagem estatica (mypy)", "mypy ."),
    (
        "secret_scan",
        "Secret scan",
        "python .agents/skills/corp-pipeline/scripts/secret_scanner.py .",
    ),
    ("wiring", "Wiring/reachability", "python -m corporate_engineer.cli audit --wiring --strict"),
    ("contracts", "Contratos de governanca", "python -m corporate_engineer.cli audit --contracts"),
    ("coverage", "Cobertura / diff-cover", "coverage report / diff-cover"),
    ("ci", "CI (GitHub Actions)", "gh pr checks <PR>"),
)

_STATUS_LABEL: dict[str, str] = {
    "PASS": "PASS",
    "FAIL": "FAIL",
    "SKIPPED": "SKIPPED",
    "NOT_EXECUTED": "NAO EXECUTADO",
}


class FileChange(BaseModel):
    """One changed path from ``git diff --name-status``."""

    model_config = ConfigDict(frozen=True)

    status: str
    path: str
    old_path: str = ""


class ChangeSummary(BaseModel):
    """Read-only summary of git changes against a base ref."""

    model_config = ConfigDict(frozen=True)

    base: str = "main"
    head: str = ""
    files_changed: tuple[str, ...] = ()
    files_added: tuple[str, ...] = ()
    files_modified: tuple[str, ...] = ()
    files_deleted: tuple[str, ...] = ()
    files_renamed: tuple[str, ...] = ()
    diffstat: str = ""


class EvidenceItem(BaseModel):
    """One executed (or explicitly not-executed) verification."""

    model_config = ConfigDict(frozen=True)

    key: str
    label: str
    status: EvidenceStatus = "NOT_EXECUTED"
    command: str = ""
    detail: str = ""
    evidence_ref: str = ""


class PrGateReport(BaseModel):
    """Canonical human-ready PR/Gate report (IMP-0144)."""

    model_config = ConfigDict(frozen=True)

    title: str
    ticket: str = ""
    summary: str = ""
    risk_level: RiskLevel = "MEDIUM"
    tier: str = "MEDIUM"
    impact: str = ""
    alternatives: tuple[str, ...] = ()
    rollback: str = ""
    next_steps: tuple[str, ...] = ()
    not_tested: tuple[str, ...] = ()
    security_notes: str = ""
    changes: ChangeSummary = Field(default_factory=ChangeSummary)
    evidence: tuple[EvidenceItem, ...] = ()
    generated_by: str = "corporate-engineer pr-report (IMP-0144)"


def default_evidence() -> list[EvidenceItem]:
    """Return the canonical checklist, every item NOT_EXECUTED."""
    return [
        EvidenceItem(key=key, label=label, command=command, status="NOT_EXECUTED")
        for key, label, command in EVIDENCE_SPECS
    ]


def _coerce_evidence(raw: EvidenceItem | dict[str, Any]) -> EvidenceItem:
    if isinstance(raw, EvidenceItem):
        return raw
    data = dict(raw)
    key = str(data.get("key", "")).strip()
    spec = next((s for s in EVIDENCE_SPECS if s[0] == key), None)
    if spec is not None:
        data.setdefault("label", spec[1])
        data.setdefault("command", spec[2])
    data.setdefault("label", key or "Evidencia")
    return EvidenceItem.model_validate(data)


def merge_evidence(
    overrides: Sequence[EvidenceItem | dict[str, Any]] | None,
) -> tuple[EvidenceItem, ...]:
    """Merge supplied evidence over the default checklist, canonical order."""
    merged: dict[str, EvidenceItem] = {item.key: item for item in default_evidence()}
    extras: dict[str, EvidenceItem] = {}
    for raw in overrides or ():
        item = _coerce_evidence(raw)
        if item.key in merged:
            merged[item.key] = item
        else:
            extras[item.key] = item

    ordered: list[EvidenceItem] = [merged[key] for key, _, _ in EVIDENCE_SPECS]
    ordered.extend(extras[key] for key in sorted(extras))
    return tuple(ordered)


def build_report(
    *,
    title: str,
    ticket: str = "",
    summary: str = "",
    risk_level: RiskLevel = "MEDIUM",
    tier: str | None = None,
    impact: str = "",
    alternatives: tuple[str, ...] | list[str] = (),
    rollback: str = "",
    next_steps: tuple[str, ...] | list[str] = (),
    not_tested: Sequence[str] = (),
    security_notes: str = "",
    changes: ChangeSummary | None = None,
    evidence: Sequence[EvidenceItem | dict[str, Any]] | None = None,
) -> PrGateReport:
    """Build a validated report. Nothing is executed or inferred as passing."""
    return PrGateReport(
        title=title,
        ticket=ticket,
        summary=summary,
        risk_level=risk_level,
        tier=(tier or risk_level),
        impact=impact,
        alternatives=tuple(alternatives),
        rollback=rollback,
        next_steps=tuple(next_steps),
        not_tested=tuple(not_tested),
        security_notes=security_notes,
        changes=changes or ChangeSummary(),
        evidence=merge_evidence(evidence),
    )


def _cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ").strip()


def _bullets(items: tuple[str, ...], empty: str) -> list[str]:
    if not items:
        return [f"- {empty}"]
    return [f"- {item}" for item in items]


def _section_header(report: PrGateReport) -> list[str]:
    meta = [f"**Risco**: `{report.risk_level}`", f"**Tier**: `{report.tier}`"]
    if report.ticket:
        meta.insert(0, f"**Ticket**: `{report.ticket}`")
    return [f"# {report.title}", "", " | ".join(meta), ""]


def _section_summary(report: PrGateReport) -> list[str]:
    return ["## 1. Resumo", "", report.summary.strip() or "_(sem resumo)_", ""]


def _section_changes(changes: ChangeSummary) -> list[str]:
    lines = [
        "## 2. O que mudou",
        "",
        f"- Base: `{changes.base}`",
        f"- Head: `{changes.head or 'desconhecida'}`",
        f"- Arquivos alterados: **{len(changes.files_changed)}**",
    ]
    if changes.diffstat.strip():
        lines += ["", "```text", changes.diffstat.strip(), "```"]
    for title, paths in (
        ("Adicionados", changes.files_added),
        ("Modificados", changes.files_modified),
        ("Removidos", changes.files_deleted),
        ("Renomeados", changes.files_renamed),
    ):
        if paths:
            lines += ["", f"**{title}:**"]
            lines.extend(f"- `{p}`" for p in paths)
    if not changes.files_changed:
        lines += ["", "- _Nenhuma alteracao git detectada (repo sem base/nao-git ou `--no-git`)._"]
    lines.append("")
    return lines


def _section_evidence(evidence: tuple[EvidenceItem, ...]) -> list[str]:
    lines = [
        "## 3. Evidencias executadas",
        "",
        "| Item | Status | Comando | Detalhe / Evidencia |",
        "|---|---|---|---|",
    ]
    for item in evidence:
        status = _STATUS_LABEL.get(item.status, item.status)
        detail = item.detail
        if item.evidence_ref:
            detail = f"{detail} ({item.evidence_ref})".strip()
        lines.append(
            f"| {_cell(item.label)} | {status} | `{_cell(item.command)}` | {_cell(detail)} |"
        )
    lines.append("")
    return lines


def _section_not_tested(report: PrGateReport) -> list[str]:
    unrun = [item.label for item in report.evidence if item.status == "NOT_EXECUTED"]
    lines = ["## 4. O que nao foi testado / NAO EXECUTADO", ""]
    if report.not_tested:
        lines.extend(_bullets(report.not_tested, ""))
    if unrun:
        lines += ["", "Checks sem evidencia executada (NAO EXECUTADO):"]
        lines.extend(f"- {label}" for label in unrun)
    if not report.not_tested and not unrun:
        lines.append("- Nenhum item pendente informado.")
    lines.append("")
    return lines


def _section_risk(report: PrGateReport) -> list[str]:
    return [
        "## 5. Risco, Impacto e Alternativas",
        "",
        f"- **Risco**: {report.risk_level} (tier {report.tier})",
        "- **Impacto**:",
        "",
        report.impact.strip() or "_Nao informado._",
        "",
        "**Alternativas consideradas:**",
        *_bullets(report.alternatives, "Nenhuma alternativa registrada."),
        "",
    ]


def _section_security(report: PrGateReport) -> list[str]:
    note = report.security_notes.strip() or (
        "Nenhum segredo deve ser commitado; o status do secret scan esta na tabela de evidencias. "
        "Ausencia de PASS na tabela significa NAO EXECUTADO, nao aprovacao."
    )
    return ["## 6. Seguranca", "", note, ""]


def _section_rollback(report: PrGateReport) -> list[str]:
    return ["## 7. Rollback", "", report.rollback.strip() or "_Nao informado._", ""]


def _section_next_steps(report: PrGateReport) -> list[str]:
    return [
        "## 8. Proximos passos",
        "",
        *_bullets(report.next_steps, "Nenhum proximo passo informado."),
        "",
        "---",
        f"_{report.generated_by}_",
        "",
    ]


def render_markdown(report: PrGateReport) -> str:
    """Render the report to deterministic Markdown (no timestamps)."""
    lines: list[str] = []
    lines += _section_header(report)
    lines += _section_summary(report)
    lines += _section_changes(report.changes)
    lines += _section_evidence(report.evidence)
    lines += _section_not_tested(report)
    lines += _section_risk(report)
    lines += _section_security(report)
    lines += _section_rollback(report)
    lines += _section_next_steps(report)
    return "\n".join(lines)


def parse_name_status(text: str) -> list[FileChange]:
    """Parse ``git diff --name-status`` output into structured changes."""
    changes: list[FileChange] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        parts = line.split("\t")
        status = parts[0].strip()
        if status[:1] in {"R", "C"} and len(parts) >= 3:
            changes.append(FileChange(status=status, old_path=parts[1], path=parts[2]))
        elif len(parts) >= 2:
            changes.append(FileChange(status=status, path=parts[1]))
    return changes


def parse_diff_stat(text: str) -> str:
    """Normalize ``git diff --stat`` output (trim only; keep deterministic)."""
    return text.strip()


def _group_changes(entries: list[FileChange], base: str, head: str, diffstat: str) -> ChangeSummary:
    added: list[str] = []
    modified: list[str] = []
    deleted: list[str] = []
    renamed: list[str] = []
    changed: list[str] = []

    def remember(path: str) -> None:
        if path and path not in changed:
            changed.append(path)

    for e in entries:
        remember(e.path)
        if e.status.startswith("A"):
            added.append(e.path)
        elif e.status.startswith("D"):
            deleted.append(e.path)
        elif e.status[:1] in {"R", "C"}:
            renamed.append(f"{e.old_path} -> {e.path}")
        else:
            modified.append(e.path)

    return ChangeSummary(
        base=base,
        head=head,
        files_changed=tuple(changed),
        files_added=tuple(added),
        files_modified=tuple(modified),
        files_deleted=tuple(deleted),
        files_renamed=tuple(renamed),
        diffstat=diffstat,
    )


def _run_git(workspace: Path, args: list[str]) -> str:
    proc = subprocess.run(
        ["git", *args],
        cwd=str(workspace),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        timeout=20,
        check=False,
    )
    if proc.returncode != 0:
        return ""
    return proc.stdout


def collect_changes(workspace: Path | str = ".", base: str = "main") -> ChangeSummary:
    """Collect real git change metadata. Never raises for non-git workspaces."""
    root = Path(workspace).resolve()
    try:
        head = _run_git(root, ["rev-parse", "--abbrev-ref", "HEAD"]).strip()
        name_status = _run_git(root, ["diff", "--name-status", f"{base}...HEAD"])
        if not name_status:
            # Fallback for branches without a merge-base with the local ref.
            name_status = _run_git(root, ["diff", "--name-status", base])
        diffstat = _run_git(root, ["diff", "--stat", f"{base}...HEAD"])
        if not diffstat:
            diffstat = _run_git(root, ["diff", "--stat", base])
    except (OSError, subprocess.SubprocessError):
        return ChangeSummary(base=base)

    entries = parse_name_status(name_status)
    return _group_changes(entries, base=base, head=head, diffstat=parse_diff_stat(diffstat))


def load_evidence_json(path: Path) -> list[dict[str, Any]]:
    """Load evidence from a JSON file (list of items or ``{"evidence": [...]}``)."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, dict) and isinstance(data.get("evidence"), list):
        return list(data["evidence"])
    if isinstance(data, list):
        return data
    raise ValueError("evidence JSON must be a list or an object with an 'evidence' list")


__all__ = [
    "ChangeSummary",
    "EvidenceItem",
    "FileChange",
    "PrGateReport",
    "build_report",
    "collect_changes",
    "default_evidence",
    "load_evidence_json",
    "merge_evidence",
    "parse_diff_stat",
    "parse_name_status",
    "render_markdown",
]
