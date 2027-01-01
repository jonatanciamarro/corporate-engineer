from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from pydantic import BaseModel, ConfigDict


class BootstrapAction(BaseModel):
    model_config = ConfigDict(frozen=True)

    path: str
    action: str
    detail: str = ""


class InitBootstrapReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    workspace: str
    mode: str
    dry_run: bool
    stack: str
    config_path: str
    baseline_path: str
    config_created: bool
    baseline_created: bool
    hooks_installed: bool
    planned_actions: tuple[BootstrapAction, ...] = ()
    actions_taken: tuple[str, ...] = ()
    warnings: tuple[str, ...] = ()


def _detect_python(workspace: Path) -> dict[str, Any] | None:
    py = (
        (workspace / "pyproject.toml").exists()
        or (workspace / "requirements.txt").exists()
        or (workspace / "setup.py").exists()
    )
    if not py:
        return None
    test_cmd, lint_cmd, typecheck_cmd = "pytest", "ruff check .", "mypy ."
    if (workspace / "pyproject.toml").exists():
        content = (workspace / "pyproject.toml").read_text(encoding="utf-8", errors="ignore")
        if "tool.uv" in content:
            test_cmd, lint_cmd, typecheck_cmd = (
                "uv run pytest",
                "uv run ruff check .",
                "uv run mypy .",
            )
        elif "tool.poetry" in content:
            test_cmd, lint_cmd, typecheck_cmd = (
                "poetry run pytest",
                "poetry run ruff check .",
                "poetry run mypy .",
            )
    return {
        "stack": "python",
        "test_cmd": test_cmd,
        "lint_cmd": lint_cmd,
        "typecheck_cmd": typecheck_cmd,
    }


def _detect_node(workspace: Path) -> dict[str, Any] | None:
    if not (workspace / "package.json").exists():
        return None
    pkg: dict[str, Any] = {}
    try:
        loaded = json.loads(
            (workspace / "package.json").read_text(encoding="utf-8", errors="ignore")
        )
        if isinstance(loaded, dict):
            pkg = loaded
    except (json.JSONDecodeError, OSError):
        pkg = {}
    scripts = pkg.get("scripts", {}) if isinstance(pkg.get("scripts", {}), dict) else {}
    dev_deps = (
        pkg.get("devDependencies", {}) if isinstance(pkg.get("devDependencies", {}), dict) else {}
    )
    has_ts = (workspace / "tsconfig.json").exists() or "typescript" in dev_deps
    pm = (
        "pnpm"
        if (workspace / "pnpm-lock.yaml").exists()
        else "yarn"
        if (workspace / "yarn.lock").exists()
        else "npm"
    )
    test_cmd = f"{pm} test" if "test" in scripts else "npm test"
    lint_cmd = f"{pm} run lint" if "lint" in scripts else "npx eslint ."
    typecheck_cmd = (
        f"{pm} run typecheck"
        if "typecheck" in scripts
        else ("npx tsc --noEmit" if has_ts else "echo 'No typecheck required'")
    )
    return {
        "stack": "typescript" if has_ts else "javascript",
        "test_cmd": test_cmd,
        "lint_cmd": lint_cmd,
        "typecheck_cmd": typecheck_cmd,
    }


def _detect_other(workspace: Path) -> dict[str, Any]:
    checks: list[tuple[bool, dict[str, Any]]] = [
        (
            (workspace / "go.mod").exists(),
            {
                "stack": "go",
                "test_cmd": "go test ./...",
                "lint_cmd": "golangci-lint run",
                "typecheck_cmd": "go vet ./...",
            },
        ),
        (
            (workspace / "Cargo.toml").exists(),
            {
                "stack": "rust",
                "test_cmd": "cargo test",
                "lint_cmd": "cargo clippy",
                "typecheck_cmd": "cargo check",
            },
        ),
        (
            (workspace / "pom.xml").exists(),
            {
                "stack": "java",
                "test_cmd": "mvn test",
                "lint_cmd": "mvn checkstyle:check",
                "typecheck_cmd": "mvn test-compile",
            },
        ),
        (
            ((workspace / "build.gradle").exists() or (workspace / "build.gradle.kts").exists()),
            {
                "stack": "java/kotlin",
                "test_cmd": "gradle test",
                "lint_cmd": "gradle check",
                "typecheck_cmd": "gradle compileTestJava",
            },
        ),
        (
            bool(list(workspace.glob("*.sln")) or list(workspace.glob("*.csproj"))),
            {
                "stack": "csharp",
                "test_cmd": "dotnet test",
                "lint_cmd": "dotnet format --verify-no-changes",
                "typecheck_cmd": "dotnet build --no-restore",
            },
        ),
        (
            (workspace / "composer.json").exists(),
            {
                "stack": "php",
                "test_cmd": "vendor/bin/phpunit",
                "lint_cmd": "php -l",
                "typecheck_cmd": "echo 'No typecheck required'",
            },
        ),
    ]
    for matched, info in checks:
        if matched:
            return info
    return {
        "stack": "generic",
        "test_cmd": "echo 'Configure test_cmd'",
        "lint_cmd": "echo 'Configure lint_cmd'",
        "typecheck_cmd": "echo 'Configure typecheck_cmd'",
    }


def _detect_stack(workspace: Path) -> dict[str, Any]:
    """Minimal stack detection for init (IMP-0142 MVP)."""
    return _detect_python(workspace) or _detect_node(workspace) or _detect_other(workspace)


def _render_config(stack_info: dict[str, Any], mode: str) -> dict[str, Any]:
    return {
        "version": 1,
        "mode": mode,
        "stack": stack_info["stack"],
        "commands": {
            "test": stack_info["test_cmd"],
            "lint": stack_info["lint_cmd"],
            "typecheck": stack_info["typecheck_cmd"],
        },
        "policy": {"fail_closed": True, "allow_push": True, "secret_scan": True},
        "safe_mode": "confirm",
        "data_policy": {
            "classification": ["PUBLIC", "INTERNAL", "SECRET"],
            "redact_logs": True,
            "block_secrets": True,
            "require_confirmation_for_destructive": True,
        },
    }


def _render_baseline_md(workspace: Path, stack_info: dict[str, Any], mode: str) -> str:
    return "\n".join(
        [
            "# Corporate Engineer Baseline",
            "",
            f"- Workspace: `{workspace}`",
            f"- Mode: `{mode}`",
            f"- Stack: `{stack_info['stack']}`",
            "",
            "## Commands (detected)",
            f"- Test: `{stack_info['test_cmd']}`",
            f"- Lint: `{stack_info['lint_cmd']}`",
            f"- Typecheck: `{stack_info['typecheck_cmd']}`",
            "",
            "## Next safe steps",
            "1. Review `.corp/config.json` and adjust commands for your repo.",
            "2. Run in advisory mode first (`mode=advisory`).",
            "3. Run secret scan and tests before enabling stricter enforcement.",
            "4. Increase enforcement gradually: advisory -> guarded -> strict.",
            "",
            "## Notes",
            "- This baseline was generated without modifying source code.",
            "- Default is non-intrusive/advisory for new repos.",
            "",
        ]
    )


def _plan_actions(
    config_path: Path, baseline_path: Path, install_hooks: bool, workspace: Path
) -> tuple[list[BootstrapAction], list[str]]:
    planned = [
        BootstrapAction(path=".corp/", action="ensure_dir", detail="create governance config dir")
    ]
    planned.append(
        BootstrapAction(
            path=".corp/config.json",
            action="keep" if config_path.exists() else "create",
            detail="config already exists" if config_path.exists() else "write advisory config",
        )
    )
    planned.append(
        BootstrapAction(
            path=".corp/baseline.md",
            action="keep" if baseline_path.exists() else "create",
            detail="baseline already exists" if baseline_path.exists() else "write baseline report",
        )
    )
    warnings: list[str] = []
    if install_hooks:
        if (workspace / ".git").exists():
            planned.append(
                BootstrapAction(
                    path=".git/hooks", action="install_hooks", detail="install corporate hooks"
                )
            )
        else:
            planned.append(
                BootstrapAction(path=".git/hooks", action="skip_hooks", detail="no .git directory")
            )
            warnings.append("No .git directory found; hooks were not installed.")
    return planned, warnings


def bootstrap_repo(
    *, workspace: Path, mode: str = "advisory", dry_run: bool = False, install_hooks: bool = True
) -> InitBootstrapReport:
    """Bootstrap corporate-engineer governance in a target workspace (IMP-0142 MVP)."""
    workspace = workspace.resolve()
    mode_norm = mode.lower().strip()
    if mode_norm not in {"advisory", "guarded", "strict"}:
        raise ValueError("mode must be one of: advisory, guarded, strict")

    stack_info = _detect_stack(workspace)
    corp_dir = workspace / ".corp"
    config_path = corp_dir / "config.json"
    baseline_path = corp_dir / "baseline.md"
    planned, warnings = _plan_actions(config_path, baseline_path, install_hooks, workspace)

    actions: list[str] = []
    config_created = False
    baseline_created = False
    hooks_installed = False
    if not dry_run:
        corp_dir.mkdir(parents=True, exist_ok=True)
        actions.append("created .corp/")
        if not config_path.exists():
            config_path.write_text(
                json.dumps(_render_config(stack_info, mode_norm), indent=2, ensure_ascii=False)
                + "\n",
                encoding="utf-8",
            )
            config_created = True
            actions.append("created .corp/config.json")
        else:
            actions.append("kept existing .corp/config.json")
        if not baseline_path.exists():
            baseline_path.write_text(
                _render_baseline_md(workspace, stack_info, mode_norm), encoding="utf-8"
            )
            baseline_created = True
            actions.append("created .corp/baseline.md")
        else:
            actions.append("kept existing .corp/baseline.md")
        if install_hooks and (workspace / ".git").exists():
            from corporate_engineer.quality.git_hooks_installer import install_git_hooks

            hooks_installed = install_git_hooks(workspace)
            actions.append(
                "installed git hooks" if hooks_installed else "failed to install git hooks"
            )
            if not hooks_installed:
                warnings.append("Hook installation returned False.")

    return InitBootstrapReport(
        workspace=str(workspace),
        mode=mode_norm,
        dry_run=dry_run,
        stack=stack_info["stack"],
        config_path=str(config_path),
        baseline_path=str(baseline_path),
        config_created=config_created,
        baseline_created=baseline_created,
        hooks_installed=hooks_installed,
        planned_actions=tuple(planned),
        actions_taken=tuple(actions),
        warnings=tuple(warnings),
    )


def load_enforcement_mode(workspace: Path | str | None = None) -> str:
    """Resolve enforcement mode (IMP-0143).

    Priority: CORP_ENFORCEMENT_MODE env > .corp/config.json > default 'strict'.
    Unknown/invalid values fail closed to 'strict'.
    """
    import os

    env = (os.environ.get("CORP_ENFORCEMENT_MODE") or "").strip().lower()
    if env in {"advisory", "guarded", "strict"}:
        return env
    root = Path(workspace).resolve() if workspace else Path.cwd().resolve()
    cfg = root / ".corp" / "config.json"
    try:
        data = json.loads(cfg.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return "strict"
    mode = str((data or {}).get("mode", "")).strip().lower() if isinstance(data, dict) else ""
    return mode if mode in {"advisory", "guarded", "strict"} else "strict"


__all__ = ["BootstrapAction", "InitBootstrapReport", "bootstrap_repo", "load_enforcement_mode"]
