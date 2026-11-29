"""Cross-platform stdio MCP launcher for the corporate-engineer workspace plugin."""

from __future__ import annotations

import os
import subprocess
import sys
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
    return Path(sys.executable)


def main() -> int:
    """Forward stdio MCP execution to the repository virtual environment."""
    repo_root = _resolve_repo_root()
    target_python = _resolve_venv_python(repo_root)
    src_dir = str(repo_root / "src")

    env = os.environ.copy()
    existing_pp = env.get("PYTHONPATH", "")
    env["PYTHONPATH"] = f"{src_dir}{os.pathsep}{existing_pp}" if existing_pp else src_dir
    env.setdefault("PYTHONUNBUFFERED", "1")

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
