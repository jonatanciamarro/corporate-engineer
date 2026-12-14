"""
Shift-Left TDD for IMP-0079 / ADR-065: opt-in OpenRouter transport for the
LLM-backed swarm executor (IMP-0078).

Pinned contracts:
- OpenRouter is strictly opt-in via ``CORP_SWARM_PROVIDER=openrouter``; the
  local OpenCode server transport remains the default and unknown provider
  values fall back to it (fail-safe local, never silent external egress);
- the API key is resolved from ``OPENROUTER_API_KEY`` in the environment,
  falling back to the workspace ``.env`` (git-ignored); it never enters the
  settings DTO, logs, or error reasons;
- requests go to ``POST /api/v1/chat/completions`` (OpenAI-compatible) with
  the model slug derived from ``model_ref``;
- HTTP/transport failures become typed ``SwarmLLMTransportError`` reasons
  that the executor already turns into labelled deterministic fallback.
"""

from __future__ import annotations

import json
import urllib.error
from email.message import Message
from pathlib import Path
from typing import Any, Self

import pytest

from corporate_engineer.models import SwarmLLMSettings, SwarmMember
from corporate_engineer.orchestrator.swarm_llm import (
    DEFAULT_OPENROUTER_MODEL_REF,
    SwarmLLMTransportError,
    build_swarm_llm_executor,
    default_openrouter_transport,
    parse_model_ref,
    resolve_openrouter_api_key,
    resolve_swarm_llm_settings,
)
from corporate_engineer.telemetry.fallback import capture_fallback_events

_FAKE_KEY = "sk-or-" + "fakefortests123456"


class _FakeResponse:
    def __init__(self, payload: dict[str, Any]) -> None:
        self._body = json.dumps(payload).encode("utf-8")

    def read(self) -> bytes:
        return self._body

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *exc: object) -> None:
        return None


class _FakeOpener:
    def __init__(
        self,
        response: dict[str, Any] | None = None,
        error: Exception | None = None,
    ) -> None:
        self.response = response or {"choices": [{"message": {"content": "APPROVED\nevidence ok"}}]}
        self.error = error
        self.requests: list[Any] = []

    def __call__(self, request: Any, timeout: float | None = None) -> _FakeResponse:
        self.requests.append(request)
        if self.error is not None:
            raise self.error
        return _FakeResponse(self.response)


def _openrouter_settings(**overrides: Any) -> SwarmLLMSettings:
    base: dict[str, Any] = {
        "enabled": True,
        "provider": "openrouter",
        "model_ref": DEFAULT_OPENROUTER_MODEL_REF,
    }
    base.update(overrides)
    return SwarmLLMSettings(**base)


def _ok_deterministic(
    member: SwarmMember, prompt: str, tool_records: list[dict[str, Any]]
) -> tuple[str, bool, str | None]:
    return ("deterministic evidence ok", True, None)


# --- Provider resolution -----------------------------------------------------------


def test_provider_defaults_to_opencode_server() -> None:
    settings = resolve_swarm_llm_settings(environ={})
    assert settings.provider == "opencode"
    assert settings.model_ref == "opencode/deepseek-v4.1-flash-free#low"


def test_provider_explicit_openrouter_selects_default_free_model() -> None:
    settings = resolve_swarm_llm_settings(environ={"CORP_SWARM_PROVIDER": "openrouter"})
    assert settings.provider == "openrouter"
    assert settings.model_ref == DEFAULT_OPENROUTER_MODEL_REF
    assert settings.model_ref == "openrouter/meta/muse-ember-1.1:free"


def test_provider_unknown_value_falls_back_to_opencode() -> None:
    settings = resolve_swarm_llm_settings(environ={"CORP_SWARM_PROVIDER": "banana"})
    assert settings.provider == "opencode"


def test_model_override_wins_for_openrouter() -> None:
    settings = resolve_swarm_llm_settings(
        environ={
            "CORP_SWARM_PROVIDER": "openrouter",
            "CORP_SWARM_MODEL": "openrouter/nvidia/nemotron-3.5-lightning:free",
        }
    )
    assert settings.model_ref == "openrouter/nvidia/nemotron-3.5-lightning:free"


def test_settings_dto_carries_no_api_key_field() -> None:
    assert "api_key" not in SwarmLLMSettings.model_fields
    assert _FAKE_KEY not in _openrouter_settings().model_dump_json()


# --- Key resolution (env > workspace .env; never logged) ---------------------------


def test_resolve_openrouter_api_key_env_wins_over_dotenv(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text(f"OPENROUTER_API_KEY={_FAKE_KEY}\n", encoding="utf-8")
    env_key = "sk-or-" + "envwins000000000"
    assert resolve_openrouter_api_key(environ={}, cwd=tmp_path) == _FAKE_KEY
    assert (
        resolve_openrouter_api_key(environ={"OPENROUTER_API_KEY": env_key}, cwd=tmp_path) == env_key
    )


def test_resolve_openrouter_api_key_missing_returns_empty(tmp_path: Path) -> None:
    assert resolve_openrouter_api_key(environ={}, cwd=tmp_path) == ""


# --- Transport ----------------------------------------------------------------------


def test_openrouter_transport_request_shape_and_slug(tmp_path: Path) -> None:
    opener = _FakeOpener()
    settings = _openrouter_settings()
    payload = {"prompt": "judge this", "model_ref": settings.model_ref}

    response = default_openrouter_transport(
        payload,
        settings,
        opener=opener,
        environ={"OPENROUTER_API_KEY": _FAKE_KEY},
        cwd=tmp_path,
    )

    assert response["choices"][0]["message"]["content"].startswith("APPROVED")
    request = opener.requests[0]
    assert request.full_url == "https://openrouter.ai/api/v1/chat/completions"
    assert request.get_header("Authorization") == f"Bearer {_FAKE_KEY}"
    body = json.loads(request.data.decode("utf-8"))
    assert body["model"] == "meta/muse-ember-1.1:free"
    assert body["messages"] == [{"role": "user", "content": "judge this"}]
    assert parse_model_ref(settings.model_ref)["id"] == "meta/muse-ember-1.1:free"


def test_openrouter_transport_missing_key_raises_typed_error(tmp_path: Path) -> None:
    opener = _FakeOpener()
    with pytest.raises(SwarmLLMTransportError) as excinfo:
        default_openrouter_transport(
            {"prompt": "hi", "model_ref": DEFAULT_OPENROUTER_MODEL_REF},
            _openrouter_settings(),
            opener=opener,
            environ={},
            cwd=tmp_path,
        )
    assert "api-key" in excinfo.value.reason
    assert opener.requests == []


def test_openrouter_transport_http_429_without_key_leak(tmp_path: Path) -> None:
    error = urllib.error.HTTPError(
        url="https://openrouter.ai/api/v1/chat/completions",
        code=429,
        msg="Too Many Requests",
        hdrs=Message(),
        fp=None,
    )
    opener = _FakeOpener(error=error)
    with pytest.raises(SwarmLLMTransportError) as excinfo:
        default_openrouter_transport(
            {"prompt": "hi", "model_ref": DEFAULT_OPENROUTER_MODEL_REF},
            _openrouter_settings(),
            opener=opener,
            environ={"OPENROUTER_API_KEY": _FAKE_KEY},
            cwd=tmp_path,
        )
    assert "429" in excinfo.value.reason
    assert _FAKE_KEY not in str(excinfo.value)


# --- Executor integration ------------------------------------------------------------


def test_executor_openrouter_without_key_falls_back_labeled(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("OPENROUTER_API_KEY", raising=False)
    monkeypatch.chdir(tmp_path)
    executor = build_swarm_llm_executor(
        deterministic=_ok_deterministic,
        settings=_openrouter_settings(),
    )
    member = SwarmMember(agent_id="arch-01", role="architect", task_prompt="x")

    with capture_fallback_events() as events:
        output = executor(member, "review", [])

    assert output.startswith("FALLBACK_DETERMINISTIC:OK")
    assert any(
        event.component == "orchestrator.swarm_llm" and "openrouter" in event.reason
        for event in events
    )


def test_executor_openrouter_approved_via_choices_response(tmp_path: Path) -> None:
    opener = _FakeOpener(
        response={"choices": [{"message": {"content": "APPROVED\nopenrouter ok"}}]}
    )

    def _transport(payload: dict[str, Any], settings: SwarmLLMSettings) -> dict[str, Any]:
        return default_openrouter_transport(
            payload,
            settings,
            opener=opener,
            environ={"OPENROUTER_API_KEY": _FAKE_KEY},
            cwd=tmp_path,
        )

    executor = build_swarm_llm_executor(
        deterministic=_ok_deterministic,
        settings=_openrouter_settings(),
        transport=_transport,
    )
    member = SwarmMember(agent_id="arch-01", role="architect", task_prompt="x")

    output = executor(member, "review", [])

    assert output.startswith("LLM:APPROVED")
    assert "openrouter ok" in output


# --- Workspace .env settings loading (environ=None path only) ----------------------


def test_resolve_settings_reads_workspace_dotenv_when_environ_none(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("CORP_SWARM_PROVIDER", raising=False)
    monkeypatch.delenv("CORP_SWARM_MODEL", raising=False)
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text(
        "CORP_SWARM_PROVIDER=openrouter\n"
        "CORP_SWARM_MODEL=openrouter/nvidia/nemotron-3.5-lightning:free\n",
        encoding="utf-8",
    )

    settings = resolve_swarm_llm_settings()

    assert settings.provider == "openrouter"
    assert settings.model_ref == "openrouter/nvidia/nemotron-3.5-lightning:free"


def test_resolve_settings_explicit_environ_bypasses_dotenv(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("CORP_SWARM_PROVIDER=openrouter\n", encoding="utf-8")

    assert resolve_swarm_llm_settings(environ={}).provider == "opencode"


def test_resolve_settings_os_environ_wins_over_dotenv(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".env").write_text("CORP_SWARM_PROVIDER=openrouter\n", encoding="utf-8")
    monkeypatch.setenv("CORP_SWARM_PROVIDER", "opencode")

    assert resolve_swarm_llm_settings().provider == "opencode"
