from __future__ import annotations

from pathlib import Path

from corporate_engineer.quality.git_hooks_installer import PRE_PUSH_SCRIPT, install_git_hooks


def _install(tmp_path: Path) -> str:
    (tmp_path / ".git" / "hooks").mkdir(parents=True, exist_ok=True)
    assert install_git_hooks(tmp_path) is True
    return (tmp_path / ".git" / "hooks" / "pre-push").read_text(encoding="utf-8")


def test_pre_push_default_remains_strict(tmp_path: Path) -> None:
    """IMP-0134: default mode stays strict (no behavior regression)."""
    hook = _install(tmp_path)
    assert "CORP_PREPUSH_MODE:-strict" in hook
    assert 'audit --strict --test-marker "not slow"' in hook
    assert "CORP_TEST_TIMEOUT=900" in hook
    assert '--workers "${CORP_PREPUSH_WORKERS:-auto}"' in hook


def test_pre_push_fast_mode_uses_blast_radius_and_light_gates(tmp_path: Path) -> None:
    """IMP-0134: fast mode runs surgical tests + contracts/wiring/secret scan."""
    hook = _install(tmp_path)
    # mode selector
    assert "CORP_PREPUSH_MODE" in hook
    assert "fast" in hook
    # fast path gates
    assert "test-surgical" in hook
    assert "--base-branch" in hook
    assert "secret_scanner.py" in hook
    assert "audit --contracts" in hook
    assert "audit --wiring" in hook
    # still explicit strict fallback/default
    assert "Strict Pre-Flight Audit" in hook


def test_pre_push_script_exposes_mode_constant() -> None:
    """IMP-0134: canonical script source contains fast-mode branch."""
    assert "CORP_PREPUSH_MODE" in PRE_PUSH_SCRIPT
    assert "test-surgical" in PRE_PUSH_SCRIPT
