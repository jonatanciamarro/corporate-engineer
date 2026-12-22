"""tests/test_subprocess_hermeticity.py - IMP-0090: subprocess calls must pin their environment.

Policy: a test that spawns a process by bare binary name (e.g. ``"python"``) must pass
``env=`` with the interpreter/tool it expects -- otherwise the result depends on the
machine PATH (the IMP-0085 pre-push failure). ``git`` repo-setup helpers are the
documented exception: git itself must come from the ambient PATH.
"""

from __future__ import annotations

import ast
from pathlib import Path

TESTS_ROOT = Path(__file__).resolve().parent

# file -> reason. Justified bare-binary calls (git setup genuinely needs the ambient PATH).
ALLOWLIST: dict[str, str] = {
    "tests/test_imp0054_honest_verification.py": "git repo setup",
    "tests/test_runtime_honesty_and_wiring.py": "git repo + branch setup",
    "tests/test_sprint4_governance_eval.py": "git repo setup for contract tests",
    "tests/test_surgical_runner.py": "git repo setup",
}

_SPAWN_FUNCS = {"run", "Popen", "check_output", "check_call", "call"}


def _bare_binary_offenders(path: Path) -> list[str]:
    """Return ``file:line: binary`` for spawn calls by bare name without ``env=``."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    offenders: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = getattr(func, "attr", "") or getattr(func, "id", "")
        if name not in _SPAWN_FUNCS:
            continue
        if any(keyword.arg == "env" for keyword in node.keywords):
            continue
        first = node.args[0] if node.args else None
        if not (isinstance(first, ast.List) and first.elts):
            continue
        head = first.elts[0]
        if not (isinstance(head, ast.Constant) and isinstance(head.value, str)):
            continue
        value = head.value
        if "/" in value or "\\" in value:
            continue
        offenders.append(f"{path.name}:{node.lineno}: {value}")
    return offenders


def test_subprocess_calls_with_bare_binaries_pin_their_env() -> None:
    """IMP-0090: bare-binary subprocess calls pass env= or are documented exceptions."""
    violations: list[str] = []
    for path in sorted(TESTS_ROOT.rglob("test_*.py")):
        relative = f"tests/{path.relative_to(TESTS_ROOT).as_posix()}"
        offenders = _bare_binary_offenders(path)
        if offenders and relative not in ALLOWLIST:
            violations.extend(offenders)
    assert not violations, (
        "Subprocessos com binário nu e sem env= (passe env= ou documente no ALLOWLIST): "
        + ", ".join(violations)
    )
