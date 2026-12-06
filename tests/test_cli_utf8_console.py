"""
Regression tests for UTF-8 console handling in the CLI entry point.

Windows consoles default to legacy code pages (e.g. ``cp1252``) that cannot
encode emoji/box-drawing characters used across the CLI output. The CLI must
force UTF-8 on its output streams so a decision report never crashes with
``UnicodeEncodeError``.
"""

from __future__ import annotations

import io
import sys

import pytest

from corporate_engineer.cli import main
from corporate_engineer.cli.main import _configure_utf8_streams


class _FakeStream:
    """Minimal text stream that records ``reconfigure`` calls."""

    def __init__(self, encoding: str) -> None:
        self.encoding = encoding
        self.reconfigure_calls: list[dict[str, object]] = []

    def reconfigure(self, **kwargs: object) -> None:
        self.reconfigure_calls.append(kwargs)
        if "encoding" in kwargs:
            self.encoding = str(kwargs["encoding"])

    def write(self, text: str) -> int:
        return len(text)

    def flush(self) -> None:
        return None

    def isatty(self) -> bool:
        return False


def test_main_forces_utf8_on_legacy_console(monkeypatch: pytest.MonkeyPatch) -> None:
    """``main`` must reconfigure cp1252 stdout/stderr to UTF-8 with replacement."""
    stdout = _FakeStream("cp1252")
    stderr = _FakeStream("cp1252")
    monkeypatch.setattr(sys, "stdout", stdout)
    monkeypatch.setattr(sys, "stderr", stderr)

    assert main([]) == 0

    expected = {"encoding": "utf-8", "errors": "replace"}
    assert expected in stdout.reconfigure_calls
    assert expected in stderr.reconfigure_calls


def test_main_leaves_utf8_console_untouched(monkeypatch: pytest.MonkeyPatch) -> None:
    """An already-UTF-8 stream must not be reconfigured."""
    stdout = _FakeStream("utf-8")
    stderr = _FakeStream("utf-8")
    monkeypatch.setattr(sys, "stdout", stdout)
    monkeypatch.setattr(sys, "stderr", stderr)

    assert main([]) == 0
    assert stdout.reconfigure_calls == []
    assert stderr.reconfigure_calls == []


def test_configure_utf8_streams_tolerates_plain_streams(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Streams without ``reconfigure`` (e.g. StringIO) are left alone, not crashed on."""
    monkeypatch.setattr(sys, "stdout", io.StringIO())
    monkeypatch.setattr(sys, "stderr", io.StringIO())

    _configure_utf8_streams()  # must not raise
