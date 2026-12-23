"""
Git utilities and pre-filled GitHub Pull Request URL generator for Corporate Pipelines.
"""

import logging
import os
import re
import subprocess
import urllib.parse
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

DEFAULT_GIT_TIMEOUT: float = 15.0


def _is_dubious_ownership_error(returncode: int, stderr: str) -> bool:
    """Return True when git fails with exit 128 due to dubious ownership."""
    return returncode == 128 and "dubious ownership" in stderr.lower()


def _summarize_git_stderr(stderr: str) -> str:
    """Strip noisy raw git usage dumps and return concise diagnostic text."""
    cleaned: list[str] = []
    for raw_line in stderr.splitlines():
        stripped = raw_line.strip()
        if not stripped:
            continue
        if stripped.lower().startswith("usage:"):
            break
        cleaned.append(stripped)
    if cleaned:
        return " | ".join(cleaned[:3])
    if "usage:" in stderr.lower():
        return "git command error (raw usage output suppressed)"
    return stderr.strip()


def _resolve_git_timeout(timeout: float | None = None) -> float:
    """Resolve Git timeout preferring explicit argument, then CORP_GIT_TIMEOUT env var, default 15.0."""
    env_val = os.getenv("CORP_GIT_TIMEOUT")
    if env_val:
        try:
            env_timeout = float(env_val)
            if timeout is None or timeout == DEFAULT_GIT_TIMEOUT:
                return env_timeout
        except ValueError:
            pass
    if timeout is not None:
        return timeout
    return DEFAULT_GIT_TIMEOUT


def run_git_command(
    args: list[str],
    *,
    cwd: Path,
    timeout_seconds: float = 3.0,
) -> tuple[int, str, str]:
    """Run a bounded git subprocess with ``shell=False`` and explicit timeout capture."""
    try:
        proc = subprocess.run(
            args,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout_seconds,
            check=False,
        )
        return int(proc.returncode), proc.stdout, proc.stderr
    except subprocess.TimeoutExpired:
        return 124, "", f"git timeout after {timeout_seconds:.1f}s"
    except OSError as exc:
        return 127, "", f"{type(exc).__name__}: {exc}"


def extract_github_repo_slug(remote_url: str) -> str:
    """Extract owner/repo slug from HTTPS or SSH Git remote URL."""
    match = re.search(r"github\.com[:/]([^/]+)/([^/\.]+)", remote_url)
    if match:
        owner, repo = match.group(1), match.group(2)
        return f"{owner}/{repo}"
    logger.warning(
        "Could not extract GitHub repo slug from remote URL '%s', falling back to default",
        remote_url,
    )
    return "jonatanciamarro/corporate-engineer"


def classify_commit_type(git_diff_or_message: str) -> Any:
    """Classifica o tipo de Conventional Commit usando o System One Router."""
    from corporate_engineer.system_one.router import SystemOneRouter

    router = SystemOneRouter()
    return router.classify_commit(git_diff_or_message)


def get_current_branch(repo_path: Path | str = ".", timeout: float | None = None) -> str:
    """Retrieve the current active Git branch name."""
    effective_timeout = _resolve_git_timeout(timeout)
    try:
        proc = subprocess.run(
            ["git", "rev-parse", "--abbrev-ref", "HEAD"],
            check=False,
            capture_output=True,
            text=True,
            cwd=str(Path(repo_path).resolve()),
            timeout=effective_timeout,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
        if _is_dubious_ownership_error(proc.returncode, proc.stderr):
            logger.warning(
                "Git dubious ownership detected in %s: %s",
                repo_path,
                _summarize_git_stderr(proc.stderr),
            )
    except subprocess.TimeoutExpired as exc:
        logger.warning("Git rev-parse timed out in get_current_branch: %s", exc)
    except (OSError, subprocess.SubprocessError):
        pass

    # Fallback to reading .git/HEAD directly
    head_file = Path(repo_path) / ".git" / "HEAD"
    if head_file.exists():
        try:
            content = head_file.read_text(encoding="utf-8").strip()
            if content.startswith("ref: refs/heads/"):
                return content.replace("ref: refs/heads/", "").strip()
        except OSError:
            pass

    return "main"


def get_remote_url(
    repo_path: Path | str = ".", remote_name: str = "origin", timeout: float | None = None
) -> str:
    """Get the fetch URL for the specified Git remote."""
    effective_timeout = _resolve_git_timeout(timeout)
    try:
        proc = subprocess.run(
            ["git", "remote", "get-url", remote_name],
            check=False,
            capture_output=True,
            text=True,
            cwd=str(Path(repo_path).resolve()),
            timeout=effective_timeout,
        )
        if proc.returncode == 0 and proc.stdout.strip():
            return proc.stdout.strip()
        if _is_dubious_ownership_error(proc.returncode, proc.stderr):
            logger.warning(
                "Git dubious ownership detected in get_remote_url(%s): %s",
                remote_name,
                _summarize_git_stderr(proc.stderr),
            )
        else:
            logger.warning(
                "Git remote get-url for '%s' returned non-zero code %d: %s",
                remote_name,
                proc.returncode,
                _summarize_git_stderr(proc.stderr),
            )
    except subprocess.TimeoutExpired as exc:
        logger.warning("Git remote get-url timed out in get_remote_url: %s", exc)
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("Subprocess error getting remote URL for '%s': %s", remote_name, exc)
    return "https://github.com/jonatanciamarro/corporate-engineer.git"


def is_branch_pushed(
    repo_path: Path | str = ".",
    branch: str | None = None,
    remote_name: str = "origin",
    timeout: float = 15.0,
) -> bool:
    """Check if the active or specified branch is pushed to remote and up-to-date."""
    effective_timeout = _resolve_git_timeout(timeout)
    resolved_path = Path(repo_path).resolve()
    target_branch = branch or get_current_branch(resolved_path)

    # Check if remote exists
    try:
        proc_remote = subprocess.run(
            ["git", "remote"],
            check=False,
            capture_output=True,
            text=True,
            cwd=str(resolved_path),
            timeout=effective_timeout,
        )
        if _is_dubious_ownership_error(proc_remote.returncode, proc_remote.stderr):
            logger.warning(
                "Git dubious ownership detected in %s while checking remotes (exit=%d): %s",
                resolved_path,
                proc_remote.returncode,
                _summarize_git_stderr(proc_remote.stderr),
            )
            return False
        if proc_remote.returncode != 0:
            logger.warning(
                "Git remote check failed (exit=%d): %s",
                proc_remote.returncode,
                _summarize_git_stderr(proc_remote.stderr),
            )
            return False
        if remote_name not in proc_remote.stdout.split():
            logger.warning("Remote '%s' not found in repository at %s", remote_name, resolved_path)
            return False
    except subprocess.TimeoutExpired as exc:
        logger.warning(
            "Git operation timed out in is_branch_pushed checking remotes (timeout=%ss): %s",
            effective_timeout,
            exc,
        )
        return False
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("Git error in is_branch_pushed checking remotes: %s", exc)
        return False

    # Check ls-remote for target branch
    try:
        git_env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
        proc = subprocess.run(
            ["git", "ls-remote", "--heads", remote_name, target_branch],
            check=False,
            capture_output=True,
            text=True,
            cwd=str(resolved_path),
            timeout=effective_timeout,
            env=git_env,
        )
        if _is_dubious_ownership_error(proc.returncode, proc.stderr):
            logger.warning(
                "Git dubious ownership detected in ls-remote (%s): %s",
                target_branch,
                _summarize_git_stderr(proc.stderr),
            )
            return False
        if proc.returncode != 0 or not proc.stdout.strip():
            return False

        # Match exact ref "refs/heads/{target_branch}"
        exact_ref = f"refs/heads/{target_branch}"
        remote_hash: str | None = None
        for line in proc.stdout.splitlines():
            parts = line.strip().split()
            if len(parts) >= 2 and parts[1] == exact_ref:
                remote_hash = parts[0]
                break

        if not remote_hash:
            return False

        # Compare with local HEAD hash
        proc_head = subprocess.run(
            ["git", "rev-parse", target_branch],
            check=False,
            capture_output=True,
            text=True,
            cwd=str(resolved_path),
            timeout=effective_timeout,
            env=git_env,
        )
        if proc_head.returncode != 0:
            logger.warning(
                "Local git rev-parse failed for branch %s (exit=%d): %s",
                target_branch,
                proc_head.returncode,
                _summarize_git_stderr(proc_head.stderr),
            )
            return False

        local_hash = proc_head.stdout.strip()
        return local_hash == remote_hash
    except subprocess.TimeoutExpired as exc:
        logger.warning(
            "Git operation timed out in is_branch_pushed (branch=%s, timeout=%ss): %s",
            target_branch,
            effective_timeout,
            exc,
        )
        return False
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("Git error in is_branch_pushed: %s", exc)
        return False


def push_branch_to_remote(
    repo_path: Path | str = ".",
    branch: str | None = None,
    remote_name: str = "origin",
    set_upstream: bool = True,
    timeout: float = 15.0,
) -> bool:
    """Push the branch to the specified remote repository."""
    effective_timeout = _resolve_git_timeout(timeout)
    resolved_path = Path(repo_path).resolve()
    target_branch = branch or get_current_branch(resolved_path)

    cmd = ["git", "push"]
    if set_upstream:
        cmd.append("-u")
    cmd.extend([remote_name, target_branch])

    try:
        git_env = {**os.environ, "GIT_TERMINAL_PROMPT": "0"}
        proc = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True,
            cwd=str(resolved_path),
            timeout=effective_timeout,
            env=git_env,
        )
        if proc.returncode != 0:
            if _is_dubious_ownership_error(proc.returncode, proc.stderr):
                logger.warning(
                    "Git dubious ownership detected in git push (exit=%d): %s",
                    proc.returncode,
                    _summarize_git_stderr(proc.stderr),
                )
            else:
                logger.warning(
                    "git push failed with exit code %d: %s",
                    proc.returncode,
                    _summarize_git_stderr(proc.stderr),
                )
        return proc.returncode == 0
    except subprocess.TimeoutExpired as exc:
        logger.warning(
            "Git push timed out (branch=%s, timeout=%ss): %s",
            target_branch,
            effective_timeout,
            exc,
        )
        return False
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("Git push error: %s", exc)
        return False


def find_pr_document(repo_path: Path | str = ".", branch: str = "") -> Path | None:
    """Locate the most relevant or latest PR markdown document in docs/pull_requests/."""
    pr_dir = Path(repo_path) / "docs" / "pull_requests"
    if not pr_dir.exists():
        return None

    pr_files = sorted(pr_dir.glob("PR-CORP-*.md"), key=lambda f: f.stat().st_mtime, reverse=True)
    if not pr_files:
        return None

    # If branch specifies ticket ID, e.g. IMP-0006
    ticket_match = re.search(r"(IMP-\d+|CORP-\d+)", branch, re.IGNORECASE)
    if ticket_match:
        ticket = ticket_match.group(1).upper()
        for f in pr_files:
            try:
                content = f.read_text(encoding="utf-8", errors="ignore")
                if ticket in content:
                    return f
            except OSError:
                continue

    # Return latest PR doc as default
    return pr_files[0]


def generate_pr_url(
    repo_path: Path | str = ".",
    branch: str | None = None,
    base: str = "main",
    pr_doc_path: Path | str | None = None,
    repo_slug: str | None = None,
    ensure_pushed: bool = True,
) -> dict[str, Any]:
    """Generate a 1-click pre-filled GitHub Pull Request creation URL with title and body.

    Ensures the branch is pushed to origin remote by default (Always-On).
    """
    resolved_path = Path(repo_path).resolve()
    active_branch = branch or get_current_branch(resolved_path)

    pushed = False
    if ensure_pushed and active_branch not in [base, "HEAD"]:
        if not is_branch_pushed(resolved_path, active_branch):
            pushed = push_branch_to_remote(resolved_path, active_branch)
        else:
            pushed = True

    if not repo_slug:
        remote_url = get_remote_url(resolved_path)
        slug = extract_github_repo_slug(remote_url)
    else:
        slug = repo_slug

    doc = (
        Path(pr_doc_path).resolve()
        if pr_doc_path
        else find_pr_document(resolved_path, active_branch)
    )

    title = f"feat: {active_branch}"
    body = f"Pull Request for branch `{active_branch}`."
    ticket_id = "N/A"

    if doc and doc.exists():
        try:
            content = doc.read_text(encoding="utf-8")
            body = content
            lines = content.splitlines()
            for line in lines:
                if line.startswith("# Pull Request:"):
                    title = line.replace("# Pull Request:", "").strip()
                    break
                elif line.startswith("# "):
                    title = line.replace("# ", "").strip()
                    break

            ticket_match = re.search(r"`(IMP-\d+|CORP-\d+)`", content)
            if ticket_match:
                ticket_id = ticket_match.group(1)
        except OSError:
            pass
    else:
        # Try reading latest commit message
        try:
            proc = subprocess.run(
                ["git", "log", "-1", "--pretty=%s"],
                check=False,
                capture_output=True,
                text=True,
                cwd=str(resolved_path),
            )
            if proc.returncode == 0 and proc.stdout.strip():
                title = proc.stdout.strip()
        except (OSError, subprocess.SubprocessError):
            pass

    params = urllib.parse.urlencode(
        {
            "quick_pull": "1",
            "title": title,
            "body": body,
        }
    )

    pr_url = f"https://github.com/{slug}/compare/{base}...{active_branch}?{params}"

    return {
        "branch": active_branch,
        "base": base,
        "title": title,
        "ticket_id": ticket_id,
        "pr_doc": str(doc) if doc else "",
        "url": pr_url,
        "pushed": pushed,
    }


def check_github_auth(
    repo_path: Path | str = ".",
    timeout: float | None = None,
) -> bool:
    """Return True when `gh` already has an authenticated session (keyring/token).

    This inspects the GitHub CLI session only: browser cookies are never read.
    """
    resolved_path = Path(repo_path).resolve()
    try:
        proc = subprocess.run(
            ["gh", "auth", "status", "--hostname", "github.com"],
            check=False,
            capture_output=True,
            text=True,
            cwd=str(resolved_path),
            timeout=_resolve_git_timeout(timeout),
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return proc.returncode == 0


def ensure_github_auth(
    repo_path: Path | str = ".",
    allow_web_login: bool = False,
    timeout: float = 300.0,
) -> str:
    """Ensure a GitHub session, returning `keyring`, `web-login` or `none`.

    An active session is always reused first. When absent, the browser OAuth
    device flow (`gh auth login --web`) only runs with explicit consent; it never
    extracts cookies from Chrome/Edge/Firefox.
    """
    if check_github_auth(repo_path):
        return "keyring"
    if not allow_web_login:
        return "none"

    resolved_path = Path(repo_path).resolve()
    cmd = [
        "gh",
        "auth",
        "login",
        "--hostname",
        "github.com",
        "--git-protocol",
        "https",
        "--web",
    ]
    try:
        proc = subprocess.run(
            cmd,
            check=False,
            cwd=str(resolved_path),
            timeout=timeout,
        )
    except (OSError, subprocess.SubprocessError):
        return "none"
    if proc.returncode == 0 and check_github_auth(repo_path):
        return "web-login"
    return "none"


def create_pull_request(
    repo_path: Path | str = ".",
    base: str = "main",
    branch: str | None = None,
    title: str | None = None,
    body: str | None = None,
    body_file: Path | str | None = None,
    timeout: float | None = None,
) -> dict[str, Any]:
    """Create (idempotently) a GitHub PR for the current branch via `gh`.

    Returns `{created, url, reason}`. Never runs from the base branch, never
    guesses credentials, and returns the existing PR URL when one already exists.
    """
    resolved_path = Path(repo_path).resolve()
    active_branch = branch or get_current_branch(resolved_path)
    if not active_branch or active_branch in {base, "HEAD"}:
        return {
            "created": False,
            "url": None,
            "reason": f"branch '{active_branch}' cannot target base '{base}'",
        }

    effective_timeout = _resolve_git_timeout(timeout)
    try:
        existing = subprocess.run(
            ["gh", "pr", "list", "--head", active_branch, "--json", "url", "--jq", ".[0].url"],
            check=False,
            capture_output=True,
            text=True,
            cwd=str(resolved_path),
            timeout=effective_timeout,
        )
        existing_url = existing.stdout.strip() if existing.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        existing_url = ""
    if existing_url:
        return {"created": False, "url": existing_url, "reason": "pull request already exists"}

    cmd = ["gh", "pr", "create", "--base", base, "--head", active_branch]
    if title:
        cmd.extend(["--title", title])
    if body_file:
        cmd.extend(["--body-file", str(body_file)])
    elif body:
        cmd.extend(["--body", body])
    else:
        cmd.append("--fill")

    try:
        proc = subprocess.run(
            cmd,
            check=False,
            capture_output=True,
            text=True,
            cwd=str(resolved_path),
            timeout=effective_timeout,
        )
    except (OSError, subprocess.SubprocessError) as exc:
        return {"created": False, "url": None, "reason": f"gh pr create failed: {exc}"}

    if proc.returncode != 0:
        return {
            "created": False,
            "url": None,
            "reason": _summarize_git_stderr(proc.stderr) or "gh pr create failed",
        }

    lines = [line.strip() for line in proc.stdout.splitlines() if line.strip()]
    url = next((line for line in lines if line.startswith("https://")), None)
    return {"created": True, "url": url, "reason": "created"}
