"""
Shift-Left TDD for IMP-0081: local ``.env`` files are excluded from
directory secret scans.

A workspace ``.env`` is the sanctioned, git-ignored home of local
credentials (now including the OpenRouter key used by the swarm LLM
executor, IMP-0079). Scanning it makes every pre-flight/hook fail on a
correctly-configured workspace. Committed templates (``.env.example`` and
siblings) stay scannable: a real secret pasted there must still be caught.
Explicit single-file scans are unchanged.
"""

from __future__ import annotations

from pathlib import Path

from corporate_engineer.quality.secret_scanner import CanonicalSecretScanner

_FAKE_OPENAI_STYLE_KEY = "sk-" + "A" * 40


def _write(path: Path, content: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


def test_scan_directory_skips_local_dotenv_files(tmp_path: Path) -> None:
    _write(tmp_path / ".env", f"OPENROUTER_API_KEY={_FAKE_OPENAI_STYLE_KEY}\n")
    _write(tmp_path / ".env.local", f"SOME_KEY={_FAKE_OPENAI_STYLE_KEY}\n")
    _write(tmp_path / "src" / ".env.production", f"SOME_KEY={_FAKE_OPENAI_STYLE_KEY}\n")

    findings = CanonicalSecretScanner().scan_directory(tmp_path)

    assert findings == []


def test_scan_directory_still_flags_committed_dotenv_templates(tmp_path: Path) -> None:
    _write(tmp_path / ".env.example", f"OPENROUTER_API_KEY={_FAKE_OPENAI_STYLE_KEY}\n")

    findings = CanonicalSecretScanner().scan_directory(tmp_path)

    assert len(findings) == 1
    assert findings[0]["file"] == ".env.example"


def test_scan_directory_still_flags_secrets_in_regular_files(tmp_path: Path) -> None:
    _write(tmp_path / "app.py", f"# key={_FAKE_OPENAI_STYLE_KEY}\n")

    findings = CanonicalSecretScanner().scan_directory(tmp_path)

    assert len(findings) == 1
    assert findings[0]["file"] == "app.py"


def test_scan_file_explicit_local_dotenv_still_scanned(tmp_path: Path) -> None:
    target = tmp_path / ".env"
    _write(target, f"OPENROUTER_API_KEY={_FAKE_OPENAI_STYLE_KEY}\n")

    findings = CanonicalSecretScanner().scan_file(target)

    assert len(findings) == 1
