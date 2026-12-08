"""
Pytest configuration and session fixtures for corporate-engineer test suite.
"""

import os
import tempfile
from pathlib import Path

import pytest

from tests.suite_tiers import apply_tier_markers


@pytest.fixture(scope="session", autouse=True)
def configure_git_safe_directory() -> None:
    """Ensure git commands within temporary directories pass dubious ownership checks."""
    gitconfig_path = (Path(__file__).parent.parent / ".gitconfig_sandbox").resolve()
    if not gitconfig_path.exists():
        gitconfig_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=gitconfig_path.parent,
                prefix=".gitconfig_sandbox.",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                tmp_path = Path(tmp_file.name)
                tmp_file.write("[safe]\n\tdirectory = *\n")
                tmp_file.flush()
            os.replace(tmp_path, gitconfig_path)
        except OSError:
            if tmp_path is not None:
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass
    os.environ["GIT_CONFIG_GLOBAL"] = str(gitconfig_path)


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    """IMP-0054 / ADR-046: tag measured E2E/pipeline files as ``slow`` for tiering."""
    apply_tier_markers(items)
