"""
Shift-Left TDD for IMP-0080 / ADR-066: generic OpenAI-compatible transport
(Coarena profile) for the LLM-backed swarm executor.

Pinned contracts:
- ``CORP_SWARM_PROVIDER=coarena`` selects the Coarena profile; the model
  defaults from ``COARENA_MODEL`` (or the historical default) and the base
  URL from ``CORP_SWARM_BASE_URL`` > ``COARENA_OPENAI_BASE_URL`` > the
  Coarena default -- the workspace ``.env`` already carrying the Coarena
  credential is enough, no new secret handling;
- ``CORP_SWARM_PROVIDER=openai-compatible`` is the generic profile and
  requires an explicit base URL;
- keys never enter settings DTOs, logs, or error reasons; HTTP failures
  become typed ``coarena:http-<code>`` reasons feeding the existing
  labelled deterministic fallback;
- gates consume the new provider exactly like the previous transports.
"""

from __future__ import annotations

import json
import urllib.error
from email.message import Message
from pathlib import Path
from typing import Any, Self

import pytest

from corporate_engineer.models import (
    HumanGateAction,
    SwarmLLMSettings,
    SwarmMember,
    TaskInput,
)
from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph
from corporate_engineer.orchestrator.swarm_llm import (
    DEFAULT_COARENA_MODEL_REF,
    SwarmLLMTransportError,
    build_swarm_llm_executor,
    default_coarena_transport,
    default_openai_compatible_transport,
    resolve_swarm_llm_settings,
)
from corporate_engineer.telemetry.fallback import capture_fallback_events

_FAKE_KEY = "coarena-" + "fakefortests1234567890"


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


def _coarena_settings(**overrides: Any) -> SwarmLLMSettings:
    base: dict[str, Any] = {
        "enabled": True,
        "provider": "coarena",
        "model_ref": DEFAULT_COARENA_MODEL_REF,
    }
    base.update(overrides)
    return SwarmLLMSettings(**base)


def _ok_deterministic(
    member: SwarmMember, prompt: str, tool_records: list[dict[str, Any]]
) -> tuple[str, bool, str | None]:
    return ("deterministic evidence ok", True, None)


# --- Provider resolution -----------------------------------------------------------


def test_provider_coarena_default_model_from_coarena_model_env() -> None:
    settings = resolve_swarm_llm_settings(
        environ={"CORP_SWARM_PROVIDER": "coarena", "COARENA_MODEL": "deepseek-v4-1-flash-1017"}
    )
    assert settings.provider == "coarena"
    assert settings.model_ref == "coarena/deepseek-v4-1-flash-1017"


def test_provider_coarena_default_model_when_env_absent() -> None:
    settings = resolve_swarm_llm_settings(environ={"CORP_SWARM_PROVIDER": "coarena"})
    assert settings.model_ref == DEFAULT_COARENA_MODEL_REF


def test_corp_swarm_model_override_wins_for_coarena() -> None:
    settings = resolve_swarm_llm_settings(
        environ={
            "CORP_SWARM_PROVIDER": "coarena",
            "COARENA_MODEL": "ignored-model",
            "CORP_SWARM_MODEL": "coarena/other-model",
        }
    )
    assert settings.model_ref == "coarena/other-model"


def test_provider_openai_compatible_accepted() -> None:
    settings = resolve_swarm_llm_settings(
        environ={
            "CORP_SWARM_PROVIDER": "openai-compatible",
            "CORP_SWARM_MODEL": "openai-compatible/some-model",
        }
    )
    assert settings.provider == "openai-compatible"
    assert settings.model_ref == "openai-compatible/some-model"


# --- Coarena transport ---------------------------------------------------------------


def test_coarena_transport_request_shape_default_base(tmp_path: Path) -> None:
    opener = _FakeOpener()
    settings = _coarena_settings()
    payload = {"prompt": "judge this", "model_ref": settings.model_ref}

    response = default_coarena_transport(
        payload,
        settings,
        opener=opener,
        environ={"COARENA_API_KEY": _FAKE_KEY},
        cwd=tmp_path,
    )

    assert response["choices"][0]["message"]["content"].startswith("APPROVED")
    request = opener.requests[0]
    assert request.full_url == "https://coarena.ai/api/v1/chat/completions"
    assert request.get_header("Authorization") == f"Bearer {_FAKE_KEY}"
    body = json.loads(request.data.decode("utf-8"))
    assert body["model"] == "deepseek-v4-1-flash-1017"
    assert body["messages"] == [{"role": "user", "content": "judge this"}]


def test_coarena_transport_base_override_strips_trailing_slash(tmp_path: Path) -> None:
    opener = _FakeOpener()
    settings = _coarena_settings()

    default_coarena_transport(
        {"prompt": "hi", "model_ref": settings.model_ref},
        settings,
        opener=opener,
        environ={
            "COARENA_API_KEY": _FAKE_KEY,
            "COARENA_OPENAI_BASE_URL": "https://example.test/v1/",
        },
        cwd=tmp_path,
    )

    assert opener.requests[0].full_url == "https://example.test/v1/chat/completions"


def test_coarena_key_from_workspace_dotenv(tmp_path: Path) -> None:
    (tmp_path / ".env").write_text(f"COARENA_API_KEY={_FAKE_KEY}\n", encoding="utf-8")
    opener = _FakeOpener()
    settings = _coarena_settings()

    default_coarena_transport(
        {"prompt": "hi", "model_ref": settings.model_ref},
        settings,
        opener=opener,
        environ={},
        cwd=tmp_path,
    )

    assert opener.requests[0].get_header("Authorization") == f"Bearer {_FAKE_KEY}"


def test_coarena_transport_missing_key_raises_typed_error(tmp_path: Path) -> None:
    opener = _FakeOpener()
    with pytest.raises(SwarmLLMTransportError) as excinfo:
        default_coarena_transport(
            {"prompt": "hi", "model_ref": DEFAULT_COARENA_MODEL_REF},
            _coarena_settings(),
            opener=opener,
            environ={},
            cwd=tmp_path,
        )
    assert excinfo.value.reason.startswith("coarena:")
    assert "api-key" in excinfo.value.reason
    assert opener.requests == []


def test_coarena_transport_http_401_without_key_leak(tmp_path: Path) -> None:
    error = urllib.error.HTTPError(
        url="https://coarena.ai/api/v1/chat/completions",
        code=401,
        msg="Unauthorized",
        hdrs=Message(),
        fp=None,
    )
    opener = _FakeOpener(error=error)
    with pytest.raises(SwarmLLMTransportError) as excinfo:
        default_coarena_transport(
            {"prompt": "hi", "model_ref": DEFAULT_COARENA_MODEL_REF},
            _coarena_settings(),
            opener=opener,
            environ={"COARENA_API_KEY": _FAKE_KEY},
            cwd=tmp_path,
        )
    assert "401" in excinfo.value.reason
    assert _FAKE_KEY not in str(excinfo.value)


def test_generic_transport_missing_base_url_raises_typed_error(tmp_path: Path) -> None:
    opener = _FakeOpener()
    settings = SwarmLLMSettings(
        enabled=True,
        provider="openai-compatible",
        model_ref="openai-compatible/some-model",
    )
    with pytest.raises(SwarmLLMTransportError) as excinfo:
        default_openai_compatible_transport(
            {"prompt": "hi", "model_ref": settings.model_ref},
            settings,
            opener=opener,
            environ={"CORP_SWARM_API_KEY": _FAKE_KEY},
            cwd=tmp_path,
        )
    assert "base-url" in excinfo.value.reason
    assert opener.requests == []


# --- Executor + gate integration -------------------------------------------------------


def test_executor_coarena_without_key_falls_back_labeled(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.delenv("COARENA_API_KEY", raising=False)
    monkeypatch.delenv("CORP_SWARM_BASE_URL", raising=False)
    monkeypatch.delenv("COARENA_OPENAI_BASE_URL", raising=False)
    monkeypatch.chdir(tmp_path)
    executor = build_swarm_llm_executor(
        deterministic=_ok_deterministic,
        settings=_coarena_settings(),
    )
    member = SwarmMember(agent_id="arch-01", role="architect", task_prompt="x")

    with capture_fallback_events() as events:
        output = executor(member, "review", [])

    assert output.startswith("FALLBACK_DETERMINISTIC:OK")
    assert any(
        event.component == "orchestrator.swarm_llm" and event.reason.startswith("coarena:")
        for event in events
    )


def test_executor_coarena_approved_via_choices_response(tmp_path: Path) -> None:
    opener = _FakeOpener(response={"choices": [{"message": {"content": "APPROVED\ncoarena ok"}}]})

    def _transport(payload: dict[str, Any], settings: SwarmLLMSettings) -> dict[str, Any]:
        return default_coarena_transport(
            payload,
            settings,
            opener=opener,
            environ={"COARENA_API_KEY": _FAKE_KEY},
            cwd=tmp_path,
        )

    executor = build_swarm_llm_executor(
        deterministic=_ok_deterministic,
        settings=_coarena_settings(),
        transport=_transport,
    )
    member = SwarmMember(agent_id="arch-01", role="architect", task_prompt="x")

    output = executor(member, "review", [])

    assert output.startswith("LLM:APPROVED")
    assert "coarena ok" in output


def test_gate1_consumes_coarena_rejection(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from corporate_engineer.orchestrator import swarm_llm

    def _rejecting(
        payload: dict[str, Any], settings: SwarmLLMSettings, **_kwargs: Any
    ) -> dict[str, Any]:
        return {"data": {"text": "REJECTED\ncoarena veto in gate test."}}

    monkeypatch.setattr(swarm_llm, "default_coarena_transport", _rejecting)
    monkeypatch.setenv("CORP_SWARM_LLM", "1")
    monkeypatch.setenv("CORP_SWARM_PROVIDER", "coarena")
    graph = AutonomousEngineeringGraph(
        task=TaskInput(
            ticket_id="IMP-0080-TEST",
            description="gate coarena test",
            workspace_path=str(tmp_path),
        )
    )

    advisory = graph.step_gate_1(topic="coarena gate test", risk_level="MEDIUM")

    assert advisory.swarm_executed is True
    assert advisory.swarm_outcome is not None and advisory.swarm_outcome.value == "REJECTED"
    assert advisory.recommended_action is HumanGateAction.REPROMPT
