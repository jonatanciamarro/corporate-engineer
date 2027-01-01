"""
Git Hooks Installer (IMP-0025 / IMP-0065).
Installs pre-commit, commit-msg and pre-push hooks in .git/hooks/ to enforce branch
discipline, Conventional Commits, zero secret leaks, linter conformity, and pre-flight
quality verification before any git commit or push.
"""

from __future__ import annotations

import os
import stat
from pathlib import Path

PRE_COMMIT_SCRIPT = """#!/usr/bin/env sh
# Corp-Pipeline Git Hook: pre-commit
# Enforces branch discipline, Zero-Secret Guard, Ruff Linting and Surgical Quality Checks
# Windows: force UTF-8 so emoji/status output never fails under cp1252 consoles.
export PYTHONIOENCODING=utf-8

if [ -f ".venv/Scripts/python" ]; then
    PYTHON_CMD=".venv/Scripts/python"
elif [ -f ".venv/bin/python" ]; then
    PYTHON_CMD=".venv/bin/python"
else
    PYTHON_CMD="python"
fi

echo "🌿 [CORP-PIPELINE PRE-COMMIT] Enforcing branch contract (IMP-0065)..."
$PYTHON_CMD -m corporate_engineer.cli audit --contracts --contracts-scope commit --path .
if [ $? -ne 0 ]; then
    echo "❌ [PRE-COMMIT REJECTED] Branch contract failed! Never commit directly to main."
    exit 1
fi

echo "🔒 [CORP-PIPELINE PRE-COMMIT] Running Zero-Secret Scanner..."
$PYTHON_CMD .agents/skills/corp-pipeline/scripts/secret_scanner.py .
if [ $? -ne 0 ]; then
    echo "❌ [PRE-COMMIT REJECTED] Secret scanner detected credentials! Commit aborted."
    exit 1
fi

echo "🔍 [CORP-PIPELINE PRE-COMMIT] Running Ruff linter..."
if [ -f ".venv/Scripts/ruff" ]; then
    RUFF_CMD=".venv/Scripts/ruff"
elif [ -f ".venv/bin/ruff" ]; then
    RUFF_CMD=".venv/bin/ruff"
else
    RUFF_CMD="ruff"
fi

$RUFF_CMD check .
if [ $? -ne 0 ]; then
    echo "❌ [PRE-COMMIT REJECTED] Ruff lint errors detected! Run 'ruff check --fix .' before committing."
    exit 1
fi

echo "✅ [CORP-PIPELINE PRE-COMMIT] All local checks passed."
exit 0
"""

COMMIT_MSG_SCRIPT = """#!/usr/bin/env sh
# Corp-Pipeline Git Hook: commit-msg
# Enforces Conventional Commits (IMP-0065 / ADR-058).
export PYTHONIOENCODING=utf-8
MESSAGE_FILE="$1"

if [ -f ".venv/Scripts/python" ]; then
    PYTHON_CMD=".venv/Scripts/python"
elif [ -f ".venv/bin/python" ]; then
    PYTHON_CMD=".venv/bin/python"
else
    PYTHON_CMD="python"
fi

MESSAGE=$(head -n 1 "$MESSAGE_FILE")
$PYTHON_CMD -m corporate_engineer.cli audit --contracts --contracts-scope message --contracts-message "$MESSAGE" --path .
if [ $? -ne 0 ]; then
    echo "❌ [COMMIT-MSG REJECTED] Use Conventional Commits: feat|fix|refactor|perf|test|docs|chore(scope): description."
    exit 1
fi
exit 0
"""

PRE_PUSH_SCRIPT = """#!/usr/bin/env sh
# Corp-Pipeline Git Hook: pre-push
# Enforces Strict Pre-Flight Audit (smoke tier) before code is pushed to remote origin
# IMP-0054 / ADR-046: smoke tier (-m "not slow") with explicit timeout budget.
# IMP-0134: optional fast mode (blast-radius tests + light gates). Default remains strict.
# Windows: force UTF-8 so emoji/status output never fails under cp1252 consoles.
export PYTHONIOENCODING=utf-8

if [ -f ".venv/Scripts/python" ]; then
    PYTHON_CMD=".venv/Scripts/python"
elif [ -f ".venv/bin/python" ]; then
    PYTHON_CMD=".venv/bin/python"
else
    PYTHON_CMD="python"
fi

# IMP-0143: enforcement mode (env CORP_ENFORCEMENT_MODE or .corp/config.json) controls default strictness.
# Safety floor: secret scan always runs. Default/fallback is strict (fail-closed).
CORP_ENFORCEMENT_MODE="${CORP_ENFORCEMENT_MODE:-}"
if [ -z "$CORP_ENFORCEMENT_MODE" ] && [ -f ".corp/config.json" ]; then
    CORP_ENFORCEMENT_MODE=$($PYTHON_CMD -c "import json; print((json.load(open('.corp/config.json',encoding='utf-8')) or {}).get('mode','strict'))" 2>/dev/null || echo strict)
fi
CORP_ENFORCEMENT_MODE="${CORP_ENFORCEMENT_MODE:-strict}"

# IMP-0134: CORP_PREPUSH_MODE=fast runs blast-radius tests + light gates (opt-in).
# Default/unknown = strict (full smoke audit). CI remains strict and mandatory.
CORP_PREPUSH_MODE="${CORP_PREPUSH_MODE:-strict}"
if [ "$CORP_ENFORCEMENT_MODE" = "guarded" ] && [ "$CORP_PREPUSH_MODE" = "strict" ]; then
    CORP_PREPUSH_MODE="fast"
fi

if [ "$CORP_ENFORCEMENT_MODE" = "advisory" ]; then
    echo "⚠️ [CORP-PIPELINE PRE-PUSH] ADVISORY mode: running checks (non-blocking) ..."
    $PYTHON_CMD .agents/skills/corp-pipeline/scripts/secret_scanner.py . || echo "⚠️ [ADVISORY] Secret scan found issues (not blocking)."
    $PYTHON_CMD -m corporate_engineer.cli audit --wiring --strict || echo "⚠️ [ADVISORY] Wiring audit found issues (not blocking)."
    echo "⚠️ [CORP-PIPELINE PRE-PUSH] ADVISORY complete. Pushing to origin (no block)."
    exit 0
fi

if [ "$CORP_PREPUSH_MODE" = "fast" ]; then
    echo "🚀 [CORP-PIPELINE PRE-PUSH] Running FAST Pre-Flight (blast-radius + light gates)..."
    $PYTHON_CMD .agents/skills/corp-pipeline/scripts/secret_scanner.py .
    if [ $? -ne 0 ]; then
        echo "❌ [PRE-PUSH REJECTED] Secret scan failed! Fix all errors before pushing."
        exit 1
    fi
    $PYTHON_CMD -m corporate_engineer.cli audit --contracts --contracts-scope push --path .
    if [ $? -ne 0 ]; then
        echo "❌ [PRE-PUSH REJECTED] Contract audit failed! Fix all errors before pushing."
        exit 1
    fi
    $PYTHON_CMD -m corporate_engineer.cli audit --wiring --strict
    if [ $? -ne 0 ]; then
        echo "❌ [PRE-PUSH REJECTED] Wiring audit failed! Fix all errors before pushing."
        exit 1
    fi
    CORP_TEST_TIMEOUT="${CORP_TEST_TIMEOUT:-900}" $PYTHON_CMD -m corporate_engineer.cli test-surgical --base-branch "${CORP_PREPUSH_BASE_BRANCH:-main}"
    if [ $? -ne 0 ]; then
        echo "❌ [PRE-PUSH REJECTED] Surgical tests failed! Fix all errors before pushing."
        exit 1
    fi
    echo "✅ [CORP-PIPELINE PRE-PUSH] FAST Pre-Flight PASS (CI still runs strict). Pushing to origin..."
    exit 0
fi

echo "🚀 [CORP-PIPELINE PRE-PUSH] Running Strict Pre-Flight Audit (smoke tier)..."
# IMP-0087: worker count is configurable per machine (default: auto).
# Low-RAM sandboxes can export CORP_PREPUSH_WORKERS=2 before pushing.
CORP_TEST_TIMEOUT=900 $PYTHON_CMD -m corporate_engineer.cli audit --strict --test-marker "not slow" --workers "${CORP_PREPUSH_WORKERS:-auto}"
if [ $? -ne 0 ]; then
    echo "❌ [PRE-PUSH REJECTED] Pre-Flight Audit failed! Fix all errors before pushing."
    exit 1
fi

echo "✅ [CORP-PIPELINE PRE-PUSH] Strict Pre-Flight Audit PASS. Pushing to origin..."
exit 0
"""


def install_git_hooks(workspace_root: Path | str | None = None) -> bool:
    """Instala os hooks corporativos pre-commit e pre-push no diretório .git/hooks/."""
    root = Path(workspace_root).resolve() if workspace_root else Path.cwd().resolve()
    git_dir = root / ".git"

    if not git_dir.exists():
        return False

    hooks_dir = git_dir / "hooks"
    hooks_dir.mkdir(parents=True, exist_ok=True)

    pre_commit_path = hooks_dir / "pre-commit"
    pre_push_path = hooks_dir / "pre-push"
    commit_msg_path = hooks_dir / "commit-msg"

    pre_commit_path.write_text(PRE_COMMIT_SCRIPT, encoding="utf-8")
    pre_push_path.write_text(PRE_PUSH_SCRIPT, encoding="utf-8")
    commit_msg_path.write_text(COMMIT_MSG_SCRIPT, encoding="utf-8")

    # Tornar executável em sistemas unix-like se aplicável
    try:
        for p in (pre_commit_path, pre_push_path, commit_msg_path):
            current_mode = os.stat(p).st_mode
            os.chmod(p, current_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
    except OSError:
        pass

    return True
