"""tests/test_sprint5_ai_integration.py - Shift-Left TDD Suite for Sprint 5.

Covers:
- IMP-0097: swarm LLM quota backoff (429) with a short-lived response cache.
- IMP-0102: harness hook ``http`` handler decision (`ADR-067 §5` leftovers).
"""

from __future__ import annotations

import pytest

from corporate_engineer.models import SwarmLLMSettings


def _settings() -> SwarmLLMSettings:
    return SwarmLLMSettings(enabled=True, provider="openrouter", model_ref="openrouter/x/y")


def test_quota_backoff_retries_429_and_caches() -> None:
    """IMP-0097: 429 is retried with exponential backoff; the response is cached within TTL."""
    from corporate_engineer.orchestrator import swarm_llm

    calls = {"n": 0}
    sleeps: list[float] = []

    def fake_transport(payload, settings):
        calls["n"] += 1
        if calls["n"] < 3:
            raise swarm_llm.SwarmLLMTransportError("openrouter:http-429")
        return {"choices": [{"message": {"content": "APPROVED: ok"}}]}

    clock = [0.0]
    text = swarm_llm._generate_text_with_quota_backoff(
        fake_transport,
        {"prompt": "judge-429"},
        _settings(),
        sleep=sleeps.append,
        clock=lambda: clock[0],
    )

    assert text == "APPROVED: ok"
    assert calls["n"] == 3
    assert sleeps == [0.5, 1.0]

    again = swarm_llm._generate_text_with_quota_backoff(
        fake_transport,
        {"prompt": "judge-429"},
        _settings(),
        sleep=sleeps.append,
        clock=lambda: clock[0],
    )
    assert again == "APPROVED: ok"
    assert calls["n"] == 3  # cache hit

    clock[0] = 61.0
    swarm_llm._generate_text_with_quota_backoff(
        fake_transport,
        {"prompt": "judge-429"},
        _settings(),
        sleep=sleeps.append,
        clock=lambda: clock[0],
    )
    assert calls["n"] == 4  # TTL expired


def test_quota_backoff_does_not_retry_non_429() -> None:
    """IMP-0097: only quota errors are retried -- other failures propagate immediately."""
    from corporate_engineer.orchestrator import swarm_llm

    sleeps: list[float] = []

    def boom(payload, settings):
        raise swarm_llm.SwarmLLMTransportError("openrouter:http-500")

    with pytest.raises(swarm_llm.SwarmLLMTransportError):
        swarm_llm._generate_text_with_quota_backoff(
            boom, {"prompt": "judge-500"}, _settings(), sleep=sleeps.append, clock=lambda: 0.0
        )
    assert sleeps == []
