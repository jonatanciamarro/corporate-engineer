"""
Shift-Left TDD for IMP-0078 / ADR-064: LLM-backed swarm role executor.

The harness (OpenCode) already runs the project swarm deterministically in
Gates 1/2, via MCP ``swarm_consensus`` and the CLI. This suite pins the LLM
executor that sits on top of the deterministic evidence:

- transport is the local OpenCode server (``POST /api/experimental/generate/text``
  through the bundled ``opencode api`` CLI), so free models work inside the
  harness without any API key in the Python process;
- an ``APPROVED``/``REJECTED`` first-line verdict is parsed honestly:
  ``REJECTED`` fails the task, ``APPROVED`` never overrides a deterministic
  hard failure;
- any transport failure (429 quota, 404 model, timeout, unparseable reply)
  falls back to the deterministic analyzer, labelled ``STATIC_PROXY`` with a
  structured ``FallbackEvent`` -- never fake ``AGENT_EXECUTED``;
- outbound prompts are secret-redacted and size-bounded;
- auto-enablement follows the harness session env and is always off under
  pytest unless explicitly forced.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from pathlib import Path
from typing import Any

import pytest

from corporate_engineer.models import (
    HumanGateAction,
    SwarmExecutionKind,
    SwarmLLMSettings,
    SwarmLLMVerdict,
    SwarmMember,
    TaskInput,
)
from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph
from corporate_engineer.orchestrator.swarm import SwarmCoordinator
from corporate_engineer.orchestrator.swarm_llm import (
    SwarmLLMTransportError,
    build_swarm_llm_executor,
    build_swarm_llm_executor_for,
    gate_executor_for,
    parse_model_ref,
    parse_swarm_verdict,
    resolve_swarm_llm_settings,
)
from corporate_engineer.telemetry.fallback import capture_fallback_events

REPO_ROOT = Path(__file__).resolve().parent.parent
Transport = Callable[[dict[str, Any], SwarmLLMSettings], dict[str, Any]]


class _FakeTransport:
    """Injectable transport double: records payloads, returns canned JSON."""

    def __init__(
        self, response: dict[str, Any] | None = None, error: Exception | None = None
    ) -> None:
        self.response = response if response is not None else {"data": {"text": "APPROVED\nok"}}
        self.error = error
        self.payloads: list[dict[str, Any]] = []

    def __call__(self, payload: dict[str, Any], settings: SwarmLLMSettings) -> dict[str, Any]:
        self.payloads.append(payload)
        if self.error is not None:
            raise self.error
        return self.response


def _settings(**overrides: Any) -> SwarmLLMSettings:
    base: dict[str, Any] = {"enabled": True, "cli_path": "opencode"}
    base.update(overrides)
    return SwarmLLMSettings(**base)


def _member(role: str = "architect", contract: str = "contract") -> SwarmMember:
    return SwarmMember(agent_id="arch-01", role=role, task_prompt="review", role_contract=contract)


def _ok_deterministic(
    member: SwarmMember, prompt: str, tool_records: list[dict[str, Any]]
) -> tuple[str, bool, str | None]:
    return ("deterministic evidence ok", True, None)


def _executor(transport: Transport, deterministic: Any = _ok_deterministic) -> Any:
    return build_swarm_llm_executor(
        deterministic=deterministic, settings=_settings(), transport=transport
    )


# --- Model ref & verdict parsing -------------------------------------------------


def test_parse_model_ref_with_variant_for_free_deepseek() -> None:
    assert parse_model_ref("opencode/deepseek-v4.1-flash-free#low") == {
        "id": "deepseek-v4.1-flash-free",
        "providerID": "opencode",
        "variant": "low",
    }


def test_parse_model_ref_bare_model_defaults_to_opencode_provider() -> None:
    assert parse_model_ref("deepseek-v4.1-flash-free") == {
        "id": "deepseek-v4.1-flash-free",
        "providerID": "opencode",
    }


def test_parse_swarm_verdict_first_line_only() -> None:
    assert parse_swarm_verdict("APPROVED\nEvidence consistent.") is SwarmLLMVerdict.APPROVED
    assert parse_swarm_verdict("**REJECTED**\nSecrets found.") is SwarmLLMVerdict.REJECTED
    assert parse_swarm_verdict("  approved - ok") is SwarmLLMVerdict.APPROVED
    assert parse_swarm_verdict("I think this is fine overall") is None
    assert parse_swarm_verdict("") is None


# --- Settings resolution (harness auto-detection, pytest-safe) -------------------


def test_settings_auto_disabled_without_harness_session() -> None:
    settings = resolve_swarm_llm_settings(environ={})
    assert settings.enabled is False


def test_settings_auto_enabled_inside_harness_session() -> None:
    settings = resolve_swarm_llm_settings(environ={"OPENCODE_SESSION_ID": "ses_abc"})
    assert settings.enabled is True


def test_settings_auto_disabled_under_pytest() -> None:
    settings = resolve_swarm_llm_settings(
        environ={"OPENCODE_SESSION_ID": "ses_abc", "PYTEST_CURRENT_TEST": "t::x"}
    )
    assert settings.enabled is False


def test_settings_force_on_and_kill_switch() -> None:
    assert resolve_swarm_llm_settings(environ={"CORP_SWARM_LLM": "1"}).enabled is True
    assert (
        resolve_swarm_llm_settings(
            environ={"CORP_SWARM_LLM": "off", "OPENCODE_SESSION_ID": "ses_abc"}
        ).enabled
        is False
    )


def test_settings_model_timeout_and_cli_overrides() -> None:
    settings = resolve_swarm_llm_settings(
        environ={
            "CORP_SWARM_LLM": "1",
            "CORP_SWARM_MODEL": "opencode/subq-savant-1.4-free",
            "CORP_SWARM_LLM_TIMEOUT_S": "999",
            "CORP_OPENCODE_BIN": "C:/tools/opencode-cli.exe",
        }
    )
    assert settings.model_ref == "opencode/subq-savant-1.4-free"
    assert settings.timeout_s == 120.0
    assert settings.cli_path == "C:/tools/opencode-cli.exe"
    assert (
        resolve_swarm_llm_settings(environ={"CORP_SWARM_LLM_TIMEOUT_S": "junk"}).timeout_s == 30.0
    )


def test_settings_default_model_is_free_deepseek_low_variant() -> None:
    assert (
        resolve_swarm_llm_settings(environ={}).model_ref == "opencode/deepseek-v4.1-flash-free#low"
    )


# --- Executor verdicts over deterministic evidence -------------------------------


def test_executor_approved_dispatches_as_agent_executed(tmp_path: Path) -> None:
    transport = _FakeTransport({"data": {"text": "APPROVED\nEvidence consistent."}})
    coordinator = SwarmCoordinator(workspace_path=tmp_path)
    coordinator.role_executor = _executor(transport)

    result = coordinator.dispatch_task(_member(), "review this change")

    assert result.execution_kind is SwarmExecutionKind.AGENT_EXECUTED
    assert result.success is True
    assert result.output.startswith("LLM:APPROVED")
    assert (
        transport.payloads
        and transport.payloads[0]["model_ref"] == "opencode/deepseek-v4.1-flash-free#low"
    )


def test_executor_rejected_fails_task_and_consensus(tmp_path: Path) -> None:
    transport = _FakeTransport({"data": {"text": "REJECTED\nHardcoded secret risk."}})
    coordinator = SwarmCoordinator(workspace_path=tmp_path)
    coordinator.role_executor = _executor(transport)

    report = coordinator.run_fan_out(
        goal="review", subtasks=[{"role": "architect", "task": "review"}]
    )

    assert report.aggregated_consensus.startswith("REJECTED")
    assert report.agent_executed_tasks == 1
    assert report.results[0].success is False
    assert "secret risk" in (report.results[0].error or "")


def test_executor_transport_error_falls_back_labeled_static_proxy(tmp_path: Path) -> None:
    transport = _FakeTransport(error=SwarmLLMTransportError("ProviderRequestError:rate_limit:429"))
    coordinator = SwarmCoordinator(workspace_path=tmp_path)
    coordinator.role_executor = _executor(transport)

    with capture_fallback_events() as events:
        result = coordinator.dispatch_task(_member(), "review this change")

    assert result.execution_kind is SwarmExecutionKind.STATIC_PROXY
    assert result.success is True
    assert result.output.startswith("FALLBACK_DETERMINISTIC:OK")
    assert "deterministic evidence ok" in result.output
    assert any(event.component == "orchestrator.swarm_llm" for event in events)


def test_executor_unparseable_reply_falls_back(tmp_path: Path) -> None:
    transport = _FakeTransport({"data": {"text": "hmm, looks fine I guess"}})
    executor = _executor(transport)

    output = executor(_member(), "review", [])

    assert output.startswith("FALLBACK_DETERMINISTIC:OK")


def test_deterministic_failure_vetoes_llm_approval(tmp_path: Path) -> None:
    def _failing(
        member: SwarmMember, prompt: str, tool_records: list[dict[str, Any]]
    ) -> tuple[str, bool, str | None]:
        return ("2 secret(s) detected", False, "2 secret(s) detected")

    transport = _FakeTransport({"data": {"text": "APPROVED\nlooks fine"}})
    coordinator = SwarmCoordinator(workspace_path=tmp_path)
    coordinator.role_executor = _executor(transport, deterministic=_failing)

    result = coordinator.dispatch_task(_member("security-reviewer"), "review")

    assert result.success is False
    assert result.output.startswith("LLM:REJECTED")
    assert "veto" in result.output.lower()


def test_outbound_prompt_redacts_secrets_and_bounds_contract() -> None:
    secret = "AKIA" + "IOSFODNN7EXAMPLE"
    member = _member(contract=("contract boilerplate " * 400) + secret)
    transport = _FakeTransport()

    _executor(transport)(member, "review target", [])

    prompt = transport.payloads[0]["prompt"]
    assert secret not in prompt
    assert len(prompt) < 6000


def test_gate_executor_for_none_when_llm_disabled_and_default_when_inactive(
    tmp_path: Path,
) -> None:
    coordinator = SwarmCoordinator(workspace_path=tmp_path)
    assert build_swarm_llm_executor_for(coordinator, settings=_settings(enabled=False)) is None
    assert (
        build_swarm_llm_executor_for(coordinator, settings=_settings(), transport=_FakeTransport())
        is not None
    )
    # Gate helper always yields an executor: deterministic default when inactive.
    assert gate_executor_for(coordinator, settings=_settings(enabled=False)) is not None


# --- Gate 1/2 automatic wiring -----------------------------------------------------


def test_gate1_consumes_llm_rejection(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    from corporate_engineer.orchestrator import swarm_llm

    def _rejecting(payload: dict[str, Any], settings: SwarmLLMSettings) -> dict[str, Any]:
        return {"data": {"text": "REJECTED\nLLM veto in gate test."}}

    monkeypatch.setattr(swarm_llm, "default_opencode_transport", _rejecting)
    monkeypatch.setenv("CORP_SWARM_LLM", "1")
    monkeypatch.setenv("CORP_SWARM_PROVIDER", "opencode")
    graph = AutonomousEngineeringGraph(
        task=TaskInput(
            ticket_id="IMP-0078-TEST",
            description="gate llm test",
            workspace_path=str(tmp_path),
        )
    )

    advisory = graph.step_gate_1(topic="llm gate test", risk_level="MEDIUM")

    assert advisory.swarm_executed is True
    assert advisory.swarm_outcome is not None and advisory.swarm_outcome.value == "REJECTED"
    assert advisory.recommended_action is HumanGateAction.REPROMPT


# --- MCP swarm_consensus wiring ----------------------------------------------------


def _call_tool(server: Any, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    response = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "tools/call",
            "params": {"name": name, "arguments": arguments},
        }
    )
    assert response is not None
    payload = response["result"]
    assert payload["isError"] is False, payload
    data = json.loads(payload["content"][0]["text"])
    assert isinstance(data, dict)
    return data


def test_mcp_swarm_consensus_use_llm_true_reports_active(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from corporate_engineer.orchestrator import swarm_llm

    def _approving(payload: dict[str, Any], settings: SwarmLLMSettings) -> dict[str, Any]:
        return {"data": {"text": "APPROVED\nmcp llm ok"}}

    monkeypatch.setattr(swarm_llm, "default_opencode_transport", _approving)
    monkeypatch.setenv("CORP_SWARM_PROVIDER", "opencode")
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer

    server = CorporateEngineerMCPServer(workspace_root=REPO_ROOT, allow_mutations=False)
    data = _call_tool(
        server,
        "swarm_consensus",
        {
            "target_description": "llm wiring check",
            "reviewer_roles": ["architect"],
            "use_llm": True,
        },
    )

    assert data["swarm_llm"]["active"] is True
    assert data["results"][0]["execution_kind"] == "AGENT_EXECUTED"


def test_mcp_swarm_consensus_use_llm_false_stays_deterministic() -> None:
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer

    server = CorporateEngineerMCPServer(workspace_root=REPO_ROOT, allow_mutations=False)
    data = _call_tool(
        server,
        "swarm_consensus",
        {
            "target_description": "deterministic check",
            "reviewer_roles": ["security-reviewer"],
            "use_llm": False,
        },
    )

    assert data["swarm_llm"]["active"] is False
    assert data["results"][0]["execution_kind"] == "STATIC_PROXY"
