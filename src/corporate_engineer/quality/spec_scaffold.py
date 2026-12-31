"""Deterministic spec scaffold/report from SDD specs (IMP-0130).

Read-only by default: extracts REQ IDs, checks test citations, and emits a
6-elo wiring checklist derived from the spec design/tasks. Optional write mode
creates only a missing test stub (never overwrites).
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from corporate_engineer.models import (
    SpecScaffoldEloStatus,
    SpecScaffoldReport,
    SpecScaffoldRequirement,
)

_REQ_ID_RE = re.compile(r"REQ-IMP-\d{4}-\d{2}")
_IMP_ID_RE = re.compile(r"IMP-\d{4}")

_ELOS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("pydantic_dto", ("dto", "pydantic", "model", "schema")),
    ("export_all", ("__all__", "export", "re-export", "reexport")),
    ("cli_subparser", ("cli", "subcommand", "subparser", "command")),
    ("refiner_mapping", ("refiner", "prompt refiner", "domain map")),
    ("wiring_audit", ("wiring", "qualitygaterunner", "wiring_auditor", "gate")),
    ("runtime_reachability", ("reachability", "hook", "mcp", "offline_tool", "runtime")),
)


def _read_text(path: Path) -> str:
    if not path.is_file():
        return ""
    try:
        return path.read_text(encoding="utf-8", errors="ignore")
    except OSError:
        return ""


def _collect_req_ids(requirements_text: str) -> list[str]:
    seen: list[str] = []
    for req_id in _REQ_ID_RE.findall(requirements_text):
        if req_id not in seen:
            seen.append(req_id)
    return seen


def _collect_test_citations(tests_root: Path, workspace_root: Path) -> dict[str, list[str]]:
    citations: dict[str, list[str]] = {}
    if not tests_root.is_dir():
        return citations
    for test_file in sorted(tests_root.rglob("*.py")):
        if not test_file.is_file():
            continue
        text = _read_text(test_file)
        if not text:
            continue
        for req_id in set(_REQ_ID_RE.findall(text)):
            try:
                rel = test_file.resolve().relative_to(workspace_root).as_posix()
            except ValueError:
                rel = test_file.as_posix()
            citations.setdefault(req_id, []).append(rel)
    for req_id, paths in citations.items():
        citations[req_id] = sorted(paths)
    return citations


def _build_elo_checklist(design_text: str, tasks_text: str) -> tuple[SpecScaffoldEloStatus, ...]:
    haystack = f"{design_text}\n{tasks_text}".lower()
    items: list[SpecScaffoldEloStatus] = []
    for elo, keywords in _ELOS:
        matched = [kw for kw in keywords if kw.lower() in haystack]
        items.append(
            SpecScaffoldEloStatus(
                elo=elo,
                present=bool(matched),
                evidence=f"keywords: {', '.join(matched)}"
                if matched
                else "no keyword found in design/tasks",
            )
        )
    return tuple(items)


def _suggest_stub_name(spec_dir: Path) -> str:
    name = spec_dir.name.strip().lower().replace("-", "_")
    if not name:
        name = "spec"
    return f"tests/test_{name}_scaffold.py"


def _render_test_stub(imp_id: str, req_ids: list[str]) -> str:
    lines: list[str] = [
        f'"""Scaffold de testes para {imp_id} (gerado por spec-scaffold, IMP-0130)."""',
        "",
        "from __future__ import annotations",
        "",
        "",
    ]
    if not req_ids:
        lines.append("def test_placeholder() -> None:")
        lines.append('    """Substitua pelo primeiro requisito real."""')
        lines.append("    assert True")
        lines.append("")
        return "\n".join(lines)
    for index, req_id in enumerate(req_ids, start=1):
        fn = f"test_{req_id.lower().replace('-', '_')}"
        lines.append(f"def {fn}() -> None:")
        lines.append(f'    """{req_id}: descreva o comportamento esperado."""')
        lines.append('    assert False, "stub pendente (RED inicial)"')
        if index != len(req_ids):
            lines.append("")
    lines.append("")
    return "\n".join(lines)


def scan_spec_scaffold(spec_dir: Path, workspace_root: Path) -> SpecScaffoldReport:
    """Build a deterministic scaffold report for one SDD spec directory."""
    spec_dir = spec_dir.resolve()
    workspace_root = workspace_root.resolve()
    requirements_text = _read_text(spec_dir / "requirements.md")
    design_text = _read_text(spec_dir / "design.md")
    tasks_text = _read_text(spec_dir / "tasks.md")

    req_ids = _collect_req_ids(requirements_text)
    citations = _collect_test_citations(workspace_root / "tests", workspace_root)

    imp_match = _IMP_ID_RE.search(spec_dir.name)
    imp_id = imp_match.group(0) if imp_match else spec_dir.name

    requirements: list[SpecScaffoldRequirement] = []
    for req_id in req_ids:
        citing = tuple(citations.get(req_id, ()))
        requirements.append(
            SpecScaffoldRequirement(
                req_id=req_id,
                has_test_citation=bool(citing),
                citing_tests=citing,
                task_covered=req_id.lower() in tasks_text.lower(),
            )
        )

    warnings: list[str] = []
    if not (spec_dir / "requirements.md").is_file():
        warnings.append("requirements.md ausente")
    if not (spec_dir / "design.md").is_file():
        warnings.append("design.md ausente")
    if not (spec_dir / "tasks.md").is_file():
        warnings.append("tasks.md ausente")
    if (spec_dir / "requirements.md").is_file() and not req_ids:
        warnings.append("nenhum REQ-IMP-XXXX-NN encontrado em requirements.md")

    elo_checklist = _build_elo_checklist(design_text, tasks_text)
    stub_path = _suggest_stub_name(spec_dir)
    suggested_test_stub = _render_test_stub(imp_id, req_ids)

    try:
        spec_dir_display = str(spec_dir.resolve().relative_to(workspace_root))
    except ValueError:
        spec_dir_display = str(spec_dir)
    return SpecScaffoldReport(
        spec_dir=spec_dir_display,
        imp_id=imp_id,
        requirements=tuple(requirements),
        elo_checklist=elo_checklist,
        warnings=tuple(warnings),
        suggested_test_stub=suggested_test_stub,
        stub_path=stub_path,
    )


def write_scaffold_stub(report: SpecScaffoldReport, workspace_root: Path) -> Path:
    """Write the suggested test stub if missing. Never overwrites."""
    target = (workspace_root / report.stub_path).resolve()
    if target.exists():
        raise FileExistsError(f"Stub j? existe (no-overwrite): {target}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(report.suggested_test_stub, encoding="utf-8")
    return target


def bdd_tdd_details(workspace: Path, ticket_id: str, risk_level: str) -> dict[str, Any]:
    """BDD/ATDD discovery for Phase 2 (IMP-0140): scaffold read-only + feature match."""
    required = risk_level in ("MEDIUM", "HIGH")
    scaffold: dict[str, Any] = {"req_ids": [], "warnings": []}
    features: list[str] = []
    if required:
        spec_dir = workspace / "docs" / "specs" / ticket_id
        req_ids: list[str] = []
        if spec_dir.is_dir():
            report = scan_spec_scaffold(spec_dir, workspace)
            req_ids = [r.req_id for r in report.requirements]
            scaffold = {"req_ids": req_ids, "warnings": list(report.warnings)}
        else:
            scaffold["warnings"] = ["spec dir ausente"]
        tokens = [ticket_id, *req_ids]
        features_dir = workspace / "tests" / "features"
        if features_dir.is_dir():
            for feat in sorted(features_dir.glob("*.feature")):
                text = feat.read_text(encoding="utf-8", errors="ignore")
                if any(tok and tok in text for tok in tokens):
                    features.append(feat.relative_to(workspace).as_posix())
    satisfied = bool(features) if required else True
    warning = ""
    if required and not satisfied:
        warning = f"BDD obrigatorio ({risk_level}) sem .feature aplicavel para {ticket_id}."
    return {
        "required": required,
        "satisfied": satisfied,
        "features": features,
        "warning": warning,
        "spec_scaffold": scaffold,
    }
