"""
Pytest configuration and session fixtures for corporate-engineer test suite.
"""

import os
import socket
import tempfile
from collections.abc import Iterator
from contextvars import ContextVar
from pathlib import Path
from typing import Any

import pytest

from tests.suite_tiers import apply_tier_markers

_ALLOW_NETWORK: ContextVar[bool] = ContextVar("_ALLOW_NETWORK", default=False)
_LOOPBACK_HOSTS = frozenset({"127.0.0.1", "::1", "localhost"})


def pytest_runtest_setup(item: pytest.Item) -> None:
    """IMP-0120: only tests explicitly marked ``allow_network`` may reach the network."""
    _ALLOW_NETWORK.set(item.get_closest_marker("allow_network") is not None)


def _is_loopback(address: Any) -> bool:
    return isinstance(address, tuple) and bool(address) and str(address[0]) in _LOOPBACK_HOSTS


@pytest.fixture(scope="session", autouse=True)
def guard_external_network() -> Iterator[None]:
    """IMP-0120: fail closed on external sockets; loopback and ``allow_network`` pass."""
    real_connect = socket.socket.connect
    real_connect_ex = socket.socket.connect_ex
    real_create_connection = socket.create_connection

    def _blocked(address: Any) -> RuntimeError:
        return RuntimeError(
            f"network access blocked in tests: {address!r} (use the allow_network marker)"
        )

    def guarded_connect(sock: socket.socket, address: Any, *args: Any) -> Any:
        if _ALLOW_NETWORK.get() or _is_loopback(address):
            return real_connect(sock, address, *args)
        raise _blocked(address)

    def guarded_connect_ex(sock: socket.socket, address: Any, *args: Any) -> Any:
        if _ALLOW_NETWORK.get() or _is_loopback(address):
            return real_connect_ex(sock, address, *args)
        raise _blocked(address)

    def guarded_create_connection(address: Any, *args: Any, **kwargs: Any) -> Any:
        if _ALLOW_NETWORK.get() or _is_loopback(address):
            return real_create_connection(address, *args, **kwargs)
        raise _blocked(address)

    # setattr keeps mypy happy with method assignment on a stdlib class.
    setattr(socket.socket, "connect", guarded_connect)  # noqa: B010
    setattr(socket.socket, "connect_ex", guarded_connect_ex)  # noqa: B010
    setattr(socket, "create_connection", guarded_create_connection)  # noqa: B010
    try:
        yield
    finally:
        setattr(socket.socket, "connect", real_connect)  # noqa: B010
        setattr(socket.socket, "connect_ex", real_connect_ex)  # noqa: B010
        setattr(socket, "create_connection", real_create_connection)  # noqa: B010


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
