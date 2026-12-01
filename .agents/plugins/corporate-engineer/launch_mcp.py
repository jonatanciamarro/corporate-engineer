"""Cross-platform stdio MCP launcher for the corporate-engineer workspace plugin."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Mapping
from datetime import datetime, timezone
from pathlib import Path


def _resolve_repo_root() -> Path:
    """Resolve repository root from .agents/plugins/corporate-engineer/launch_mcp.py."""
    return Path(__file__).resolve().parent.parent.parent.parent


def _resolve_venv_python(repo_root: Path) -> Path:
    """Return the repository .venv Python executable if present, else current interpreter."""
    candidates = (
        repo_root / ".venv" / "Scripts" / "python.exe",
        repo_root / ".venv" / "bin" / "python",
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate
    sys.stderr.write(
        json.dumps(
            {
                "event": "fallback_triggered",
                "component": "launch_mcp.py",
                "primary": ".venv python",
                "fallback": sys.executable,
                "reason": "Repository .venv python not found; falling back to sys.executable",
                "action_required": "Create .venv in repository root",
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        + "\n"
    )
    sys.stderr.flush()
    return Path(sys.executable)


def build_child_env(
    repo_root: Path,
    target_python: Path,
    base_env: Mapping[str, str] | None = None,
) -> dict[str, str]:
    """Build deterministic subprocess environment with src/ PYTHONPATH and venv PATH."""
    env = dict(os.environ if base_env is None else base_env)
    src_dir = str(repo_root / "src")
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{src_dir}{os.pathsep}{existing_pp}" if existing_pp else src_dir

    bin_dir = str(target_python.parent)
    existing_path = env.get("PATH", "")
    path_entries = [entry for entry in existing_path.split(os.pathsep) if entry]
    norm_entries = {entry.lower() if os.name == "nt" else entry for entry in path_entries}
    norm_bin = bin_dir.lower() if os.name == "nt" else bin_dir
    if norm_bin not in norm_entries:
        env["PATH"] = f"{bin_dir}{os.pathsep}{existing_path}" if existing_path else bin_dir

    env.setdefault("PYTHONUNBUFFERED", "1")
    return env


def main() -> int:
    """Forward stdio MCP execution to the repository virtual environment."""
    repo_root = _resolve_repo_root()
    target_python = _resolve_venv_python(repo_root)
    env = build_child_env(repo_root, target_python)

    forwarded_args = sys.argv[1:] or [
        "-m",
        "corporate_engineer.cli",
        "mcp",
        "serve",
        "--workspace",
        str(repo_root),
    ]
    completed = subprocess.run(
        [str(target_python), *forwarded_args],
        cwd=str(Path(__file__).resolve().parent),
        env=env,
        stdin=sys.stdin,
        stdout=sys.stdout,
        stderr=sys.stderr,
        check=False,
    )
    return int(completed.returncode)


if __name__ == "__main__":
    raise SystemExit(main())
