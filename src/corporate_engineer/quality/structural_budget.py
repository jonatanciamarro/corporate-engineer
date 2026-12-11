"""
Structural budget auditor with ratchet baseline (IMP-0069 / ADR-061).

Measures every Python file of the workspace with AST and enforces three budgets:
file LOC (FAIL > 800, WARN > 400), function LOC (FAIL > 120) and public methods
per class (FAIL > 15). A JSON baseline freezes the violations already accepted:
a frozen entry can never grow (``baseline_growth`` FAIL) and shrinking entries
surface as ``baseline_stale`` WARN so they can be pruned.

Kill switch: ``CORP_STRUCTURAL_BUDGET=off`` disables the audit entirely.
"""

from __future__ import annotations

import ast
import json
import os
from collections.abc import Iterator
from pathlib import Path

from corporate_engineer.models import (
    StructuralBudgetReport,
    StructuralBudgetSeverity,
    StructuralBudgetViolation,
)

__all__ = [
    "CLASS_METHODS_FAIL",
    "DEFAULT_BASELINE_PATH",
    "FILE_LOC_FAIL",
    "FILE_LOC_WARN",
    "FUNCTION_LOC_FAIL",
    "KILL_SWITCH_ENV",
    "StructuralBudgetAuditor",
]

FILE_LOC_FAIL = 800
FILE_LOC_WARN = 400
FUNCTION_LOC_FAIL = 120
CLASS_METHODS_FAIL = 15
DEFAULT_BASELINE_PATH = Path(".agents") / "orchestration" / "structural-budget-baseline.json"
KILL_SWITCH_ENV = "CORP_STRUCTURAL_BUDGET"
_EXCLUDED_PARTS = frozenset({"__pycache__", "node_modules", "venv", "build", "dist"})

_Finding = tuple[str, str, int, int, StructuralBudgetSeverity]


class StructuralBudgetAuditor:
    """AST structural budget audit with a non-growth ratchet baseline."""

    def __init__(
        self,
        workspace_root: str | Path = ".",
        baseline_path: str | Path | None = None,
    ) -> None:
        self.workspace_root = Path(workspace_root).resolve()
        raw_baseline = Path(baseline_path) if baseline_path is not None else DEFAULT_BASELINE_PATH
        self.baseline_path = (
            raw_baseline if raw_baseline.is_absolute() else self.workspace_root / raw_baseline
        )

    # -- discovery ---------------------------------------------------------

    @staticmethod
    def _is_excluded(part: str) -> bool:
        return part.startswith(".") or part in _EXCLUDED_PARTS

    def _iter_source_files(self) -> Iterator[Path]:
        for current_root, dirnames, filenames in os.walk(self.workspace_root):
            dirnames[:] = sorted(name for name in dirnames if not self._is_excluded(name))
            for name in sorted(filenames):
                if name.endswith(".py"):
                    yield Path(current_root) / name

    # -- kill switch & baseline -------------------------------------------

    @staticmethod
    def kill_switch_active() -> bool:
        """Return True when ``CORP_STRUCTURAL_BUDGET`` disables the audit."""
        return os.environ.get(KILL_SWITCH_ENV, "").strip().lower() in {"off", "0", "false"}

    def load_baseline(self) -> dict[str, int]:
        """Load the frozen baseline entries (``key -> measured``), tolerating absence."""
        if not self.baseline_path.is_file():
            return {}
        try:
            raw = json.loads(self.baseline_path.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            return {}
        entries = raw.get("entries", {}) if isinstance(raw, dict) else {}
        if not isinstance(entries, dict):
            return {}
        frozen: dict[str, int] = {}
        for key, value in entries.items():
            try:
                frozen[str(key)] = int(value)
            except (TypeError, ValueError):
                continue
        return frozen

    def write_baseline(self) -> Path:
        """Freeze all current FAIL-level violations into the baseline JSON."""
        entries: dict[str, int] = {}
        for path in self._iter_source_files():
            relative = path.relative_to(self.workspace_root).as_posix()
            for rule, symbol, measured, _limit, severity in self._measure_file(path):
                if severity is StructuralBudgetSeverity.FAIL:
                    entries[self._baseline_key(rule, relative, symbol)] = measured
        self.baseline_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"version": 1, "entries": dict(sorted(entries.items()))}
        self.baseline_path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        return self.baseline_path

    @staticmethod
    def _baseline_key(rule: str, relative: str, symbol: str) -> str:
        return f"{rule}:{relative}:{symbol}"

    # -- measurement -------------------------------------------------------

    def _measure_file(self, path: Path) -> list[_Finding]:
        try:
            source = path.read_text(encoding="utf-8", errors="replace")
        except OSError:
            return []
        findings: list[_Finding] = []
        loc = len(source.splitlines())
        if loc > FILE_LOC_FAIL:
            findings.append(("file_loc", "", loc, FILE_LOC_FAIL, StructuralBudgetSeverity.FAIL))
        elif loc > FILE_LOC_WARN:
            findings.append(("file_loc", "", loc, FILE_LOC_WARN, StructuralBudgetSeverity.WARN))
        try:
            tree = ast.parse(source)
        except SyntaxError:
            return findings
        findings.extend(self._measure_tree(tree))
        return findings

    @classmethod
    def _measure_tree(cls, tree: ast.AST) -> list[_Finding]:
        findings: list[_Finding] = []

        def visit(node: ast.AST, qualname: str) -> None:
            for child in ast.iter_child_nodes(node):
                if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    name = f"{qualname}.{child.name}" if qualname else child.name
                    span = (child.end_lineno or child.lineno) - child.lineno + 1
                    if span > FUNCTION_LOC_FAIL:
                        findings.append(
                            (
                                "function_loc",
                                name,
                                span,
                                FUNCTION_LOC_FAIL,
                                StructuralBudgetSeverity.FAIL,
                            )
                        )
                    visit(child, name)
                elif isinstance(child, ast.ClassDef):
                    name = f"{qualname}.{child.name}" if qualname else child.name
                    methods = sum(
                        isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef))
                        for member in child.body
                    )
                    if methods > CLASS_METHODS_FAIL:
                        findings.append(
                            (
                                "class_methods",
                                name,
                                methods,
                                CLASS_METHODS_FAIL,
                                StructuralBudgetSeverity.FAIL,
                            )
                        )
                    visit(child, name)
                else:
                    visit(child, qualname)

        visit(tree, "")
        return findings

    # -- audit -------------------------------------------------------------

    def run(self) -> StructuralBudgetReport:
        """Measure the workspace, apply the ratchet baseline and build the report."""
        if self.kill_switch_active():
            return StructuralBudgetReport()
        baseline = self.load_baseline()
        violations: list[StructuralBudgetViolation] = []
        files_scanned = 0
        for path in self._iter_source_files():
            files_scanned += 1
            relative = path.relative_to(self.workspace_root).as_posix()
            for rule, symbol, measured, limit, severity in self._measure_file(path):
                frozen = baseline.get(self._baseline_key(rule, relative, symbol))
                if frozen is not None:
                    if measured > frozen:
                        violations.append(
                            StructuralBudgetViolation(
                                rule="baseline_growth",
                                path=relative,
                                symbol=symbol,
                                measured=measured,
                                limit=frozen,
                                severity=StructuralBudgetSeverity.FAIL,
                            )
                        )
                    elif measured < frozen:
                        violations.append(
                            StructuralBudgetViolation(
                                rule="baseline_stale",
                                path=relative,
                                symbol=symbol,
                                measured=measured,
                                limit=frozen,
                                severity=StructuralBudgetSeverity.WARN,
                            )
                        )
                    continue
                violations.append(
                    StructuralBudgetViolation(
                        rule=rule,
                        path=relative,
                        symbol=symbol,
                        measured=measured,
                        limit=limit,
                        severity=severity,
                    )
                )
        return StructuralBudgetReport(
            violations=tuple(violations),
            baseline_size=len(baseline),
            files_scanned=files_scanned,
        )
