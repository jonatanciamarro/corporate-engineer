"""End-to-end traceability matrix (IMP-0152 / ADR-077).

Deterministic, read-only matrix linking each requirement ID from SDD specs to:
- spec risk level (LOW/MEDIUM/HIGH; defaults to MEDIUM when absent),
- tests citing the REQ-ID in ``tests/**/*.py``,
- BDD scenarios in ``tests/features/*.feature`` (by REQ-ID or ticket),
- source files ``src/**/*.py`` referenced by the spec, and
- PR docs in ``docs/pull_requests/PR-*.md`` mentioning the ticket/REQ.

MEDIUM/HIGH requirements without test citation or BDD scenario become gaps
(fail-closed); LOW requirements without evidence are reported as NOT_REQUIRED.
Citations outside ``tests/`` never count. Output contains only normalized
workspace-relative POSIX paths, never file contents or absolute paths.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict

RiskLevel = Literal["LOW", "MEDIUM", "HIGH"]
TraceStatus = Literal["COVERED", "GAP", "NOT_REQUIRED"]

_REQ_ID_RE = re.compile(r"REQ-IMP-\d{4}-\d{2}")
_REQ_LINE_RE = re.compile(r"^\s*[-*]\s*(REQ-IMP-\d{4}-\d{2})\s*:\s*(.*?)\s*$", re.MULTILINE)
_RISK_RE = re.compile(r"(?im)^\s*(?:[-*]\s*)?(?:risco|risk|tier)\s*[:=]\s*(LOW|MEDIUM|HIGH)\b")
_IMP_ID_RE = re.compile(r"IMP-\d{4}")
_SRC_PATH_RE = re.compile(r"src/[A-Za-z0-9_./-]+\.py")
_SCENARIO_RE = re.compile(r"(?m)^\s*(?:Cenario|Cenário|Scenario)\s*:\s*(.+?)\s*$")


class RequirementTrace(BaseModel):
    """Traceability row for one requirement ID."""

    model_config = ConfigDict(frozen=True)

    req_id: str
    ticket: str
    spec_path: str
    risk_level: RiskLevel = "MEDIUM"
    description: str = ""
    tests: tuple[str, ...] = ()
    scenarios: tuple[str, ...] = ()
    source_files: tuple[str, ...] = ()
    pr_refs: tuple[str, ...] = ()
    status: TraceStatus = "COVERED"


class TraceabilityGap(BaseModel):
    """Blocking coverage gap for a MEDIUM/HIGH requirement."""

    model_config = ConfigDict(frozen=True)

    req_id: str
    ticket: str
    risk_level: RiskLevel
    reason: str


class TraceabilityMatrix(BaseModel):
    """Consolidated deterministic traceability matrix (IMP-0152)."""

    model_config = ConfigDict(frozen=True)

    tickets: tuple[str, ...] = ()
    requirements: tuple[RequirementTrace, ...] = ()
    gaps: tuple[TraceabilityGap, ...] = ()
    passed: bool = True
    generated_by: str = "corporate-engineer traceability (IMP-0152)"


def _read_text(path: Path) -> str:
    if not path.is_file():
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _rel_safe(path: Path, workspace_root: Path) -> str:
    """Return normalized POSIX path relative to root, or '' when outside/unreadable."""
    try:
        return path.resolve().relative_to(workspace_root.resolve()).as_posix()
    except (ValueError, OSError):
        return ""


def _extract_requirements(text: str) -> list[tuple[str, str]]:
    descriptions: dict[str, str] = {}
    for match in _REQ_LINE_RE.finditer(text):
        descriptions.setdefault(match.group(1), match.group(2).strip())
    ordered: list[str] = []
    for req_id in _REQ_ID_RE.findall(text):
        if req_id not in ordered:
            ordered.append(req_id)
    return [(req_id, descriptions.get(req_id, "")) for req_id in ordered]


def _extract_risk(*texts: str) -> RiskLevel:
    combined = "\n".join(texts)
    match = _RISK_RE.search(combined)
    if match:
        value = match.group(1).upper()
        if value in {"LOW", "MEDIUM", "HIGH"}:
            return value  # type: ignore[return-value]
    return "MEDIUM"


def _collect_test_citations(tests_root: Path, workspace_root: Path) -> dict[str, list[str]]:
    citations: dict[str, set[str]] = {}
    if not tests_root.is_dir():
        return {}
    for test_file in sorted(tests_root.rglob("*.py")):
        if not test_file.is_file():
            continue
        rel = _rel_safe(test_file, workspace_root)
        if not rel:
            continue
        text = _read_text(test_file)
        if not text:
            continue
        for req_id in set(_REQ_ID_RE.findall(text)):
            citations.setdefault(req_id, set()).add(rel)
    return {req_id: sorted(paths) for req_id, paths in citations.items()}


def _collect_feature_records(
    features_root: Path, workspace_root: Path
) -> list[tuple[str, str, tuple[str, ...], set[str]]]:
    records: list[tuple[str, str, tuple[str, ...], set[str]]] = []
    if not features_root.is_dir():
        return records
    for feature_file in sorted(features_root.glob("*.feature")):
        if not feature_file.is_file():
            continue
        rel = _rel_safe(feature_file, workspace_root)
        if not rel:
            continue
        text = _read_text(feature_file)
        if not text:
            continue
        scenario_names = tuple(name.strip() for name in _SCENARIO_RE.findall(text))
        direct_reqs = set(_REQ_ID_RE.findall(text))
        records.append((rel, text, scenario_names, direct_reqs))
    return records


def _collect_pr_docs(
    workspace_root: Path,
) -> list[tuple[str, str]]:
    pr_dir = workspace_root / "docs" / "pull_requests"
    docs: list[tuple[str, str]] = []
    if not pr_dir.is_dir():
        return docs
    for pr_file in sorted(pr_dir.glob("PR-*.md")):
        if not pr_file.is_file():
            continue
        rel = _rel_safe(pr_file, workspace_root)
        if not rel:
            continue
        text = _read_text(pr_file)
        if text:
            docs.append((rel, text))
    return docs


def _ticket_from_spec_dir(spec_dir: Path) -> str:
    match = _IMP_ID_RE.search(spec_dir.name)
    return match.group(0) if match else spec_dir.name


def build_traceability_matrix(  # noqa: C901, PLR0912
    workspace_root: Path | str = ".", *, ticket: str | None = None
) -> TraceabilityMatrix:
    """Build the deterministic traceability matrix for all specs (or one ticket)."""
    root = Path(workspace_root).resolve()
    specs_root = root / "docs" / "specs"
    if not specs_root.is_dir():
        return TraceabilityMatrix()

    spec_dirs = sorted(
        p for p in specs_root.iterdir() if p.is_dir() and (p / "requirements.md").is_file()
    )
    if ticket:
        wanted = ticket.strip().upper()
        spec_dirs = [p for p in spec_dirs if p.name.upper().startswith(wanted)]

    citations = _collect_test_citations(root / "tests", root)
    feature_records = _collect_feature_records(root / "tests" / "features", root)
    pr_docs = _collect_pr_docs(root)

    tickets: list[str] = []
    requirements: list[RequirementTrace] = []
    gaps: list[TraceabilityGap] = []

    for spec_dir in spec_dirs:
        spec_ticket = _ticket_from_spec_dir(spec_dir)
        req_text = _read_text(spec_dir / "requirements.md")
        design_text = _read_text(spec_dir / "design.md")
        tasks_text = _read_text(spec_dir / "tasks.md")
        risk = _extract_risk(req_text, design_text, tasks_text)
        spec_rel = _rel_safe(spec_dir / "requirements.md", root) or spec_dir.name

        source_files: list[str] = []
        combined_spec = f"{req_text}\n{design_text}\n{tasks_text}"
        for candidate in sorted(set(_SRC_PATH_RE.findall(combined_spec))):
            if (root / candidate).is_file() and candidate not in source_files:
                source_files.append(candidate)

        if spec_ticket not in tickets:
            tickets.append(spec_ticket)

        for req_id, description in _extract_requirements(req_text):
            tests = tuple(citations.get(req_id, ()))
            scenario_items: list[str] = []
            for feature_rel, feature_text, scenario_names, _direct_reqs in feature_records:
                links_by_req = req_id in feature_text
                links_by_ticket = spec_ticket in feature_text
                if links_by_req or links_by_ticket:
                    for name in scenario_names:
                        item = f"{feature_rel}::{name}"
                        if item not in scenario_items:
                            scenario_items.append(item)
            pr_refs = tuple(
                sorted(rel for rel, text in pr_docs if spec_ticket in text or req_id in text)
            )
            status: TraceStatus = "COVERED"
            if risk in {"MEDIUM", "HIGH"}:
                if not tests and not scenario_items:
                    status = "GAP"
                    reason = (
                        "Requisito MEDIUM/HIGH sem teste citado em tests/ "
                        "nem cenario BDD em tests/features/."
                    )
                    gaps.append(
                        TraceabilityGap(
                            req_id=req_id,
                            ticket=spec_ticket,
                            risk_level=risk,
                            reason=reason,
                        )
                    )
            elif not tests and not scenario_items:
                status = "NOT_REQUIRED"
            requirements.append(
                RequirementTrace(
                    req_id=req_id,
                    ticket=spec_ticket,
                    spec_path=spec_rel,
                    risk_level=risk,
                    description=description,
                    tests=tests,
                    scenarios=tuple(scenario_items),
                    source_files=tuple(source_files),
                    pr_refs=pr_refs,
                    status=status,
                )
            )

    return TraceabilityMatrix(
        tickets=tuple(tickets),
        requirements=tuple(requirements),
        gaps=tuple(gaps),
        passed=not gaps,
    )


def _cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ").strip()


def _join(items: tuple[str, ...]) -> str:
    return ", ".join(items) if items else "-"


def render_traceability_markdown(matrix: TraceabilityMatrix) -> str:
    """Render the matrix as deterministic Markdown (no timestamps)."""
    covered = sum(1 for r in matrix.requirements if r.status == "COVERED")
    not_required = sum(1 for r in matrix.requirements if r.status == "NOT_REQUIRED")
    status = "PASS" if matrix.passed else "FAIL"
    lines = [
        "# Matriz de Rastreabilidade (REQ <-> Teste <-> Cenario <-> Codigo <-> PR)",
        "",
        f"- Status: **{status}**",
        f"- Tickets: {', '.join(matrix.tickets) if matrix.tickets else '-'}",
        f"- Requisitos: {len(matrix.requirements)}",
        f"- Cobertos: {covered}",
        f"- Nao exigidos (LOW): {not_required}",
        f"- Gaps: {len(matrix.gaps)}",
        "",
        "## Matriz",
        "",
        "| REQ | Ticket | Risco | Spec | Testes | Cenarios | Codigo | PRs | Status |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for row in matrix.requirements:
        lines.append(
            "| "
            + " | ".join(
                [
                    _cell(row.req_id),
                    _cell(row.ticket),
                    _cell(row.risk_level),
                    _cell(row.spec_path),
                    _cell(_join(row.tests)),
                    _cell(_join(row.scenarios)),
                    _cell(_join(row.source_files)),
                    _cell(_join(row.pr_refs)),
                    _cell(row.status),
                ]
            )
            + " |"
        )
    lines += ["", "## Gaps", ""]
    if matrix.gaps:
        for gap in matrix.gaps:
            lines.append(f"- {gap.req_id} ({gap.ticket}, {gap.risk_level}): {gap.reason}")
    else:
        lines.append("- Nenhum gap de rastreabilidade.")
    lines += ["", "---", f"_{matrix.generated_by}_", ""]
    return "\n".join(lines)


__all__ = [
    "RequirementTrace",
    "TraceabilityGap",
    "TraceabilityMatrix",
    "build_traceability_matrix",
    "render_traceability_markdown",
]
