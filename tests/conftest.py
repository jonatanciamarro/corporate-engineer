"""
Pytest configuration and session fixtures for corporate-engineer test suite.
"""

import os
from pathlib import Path

import pytest

from tests.suite_tiers import apply_tier_markers


@pytest.fixture(scope="session", autouse=True)
def configure_git_safe_directory() -> None:
    """Ensure git commands within temporary directories pass dubious ownership checks."""
    gitconfig_path = (Path(__file__).parent.parent / ".gitconfig_sandbox").resolve()
    if not gitconfig_path.exists():
        gitconfig_path.write_text("[safe]\n\tdirectory = *\n", encoding="utf-8")
    os.environ["GIT_CONFIG_GLOBAL"] = str(gitconfig_path)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """IMP-0054 / ADR-046: tag measured E2E/pipeline files as ``slow`` for tiering."""
    apply_tier_markers(items)
