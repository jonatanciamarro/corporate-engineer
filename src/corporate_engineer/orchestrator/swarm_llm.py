"""
LLM-backed swarm role executor via the local OpenCode server (IMP-0078 / ADR-064).

Transport is ``POST /api/experimental/generate/text`` on the running OpenCode
service, invoked through the bundled ``opencode api`` CLI (which performs
service discovery and authentication). No API key ever enters this process:
the server owns provider credentials, which is also the only way free-tier
models answer outside an interactive session.

Marker protocol consumed by ``SwarmCoordinator.dispatch_task``:

- ``LLM:APPROVED:<rationale>`` -- LLM judged the deterministic evidence OK.
- ``LLM:REJECTED:<rationale>`` -- LLM rejected, or deterministic hard
  failure vetoed an LLM approval. The task fails, honestly.
- ``FALLBACK_DETERMINISTIC:OK:...`` / ``FALLBACK_DETERMINISTIC:FAIL:...`` --
  transport unavailable/unparseable; the deterministic analyzer result is
  used and labelled ``STATIC_PROXY`` (never fake ``AGENT_EXECUTED``).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from collections.abc import Callable, Mapping
from pathlib import Path
from typing import TYPE_CHECKING, Any

from corporate_engineer.models import (
    GateAdvisoryReport,
    HumanGateAction,
    SwarmGateOutcome,
    SwarmLLMSettings,
    SwarmLLMVerdict,
    SwarmMember,
)
from corporate_engineer.quality.secret_scanner import CanonicalSecretScanner
from corporate_engineer.telemetry.fallback import emit_fallback_event

if TYPE_CHECKING:
    from corporate_engineer.orchestrator.swarm import SwarmCoordinator

__all__ = [
    "DEFAULT_MODEL_REF",
    "SwarmLLMTransportError",
    "build_swarm_llm_executor",
    "build_swarm_llm_executor_for",
    "default_opencode_transport",
    "gate_executor_for",
    "parse_model_ref",
    "parse_swarm_verdict",
    "resolve_swarm_llm_settings",
    "run_gate_swarm_review",
]

DEFAULT_MODEL_REF = "opencode/deepseek-v4.1-flash-free#low"
_GENERATE_PATH = "/api/experimental/generate/text"
_CONTRACT_LIMIT = 1200
_TARGET_LIMIT = 800
_EVIDENCE_LIMIT = 800
_TOOLS_LIMIT = 800
_RATIONALE_LIMIT = 400


class SwarmLLMTransportError(RuntimeError):
    """The local OpenCode generate call could not produce assistant text."""

    def __init__(self, reason: str) -> None:
        super().__init__(reason)
        self.reason = reason


Transport = Callable[[dict[str, Any], SwarmLLMSettings], dict[str, Any]]
DeterministicAnalyzer = Callable[
    [SwarmMember, str, list[dict[str, Any]]], tuple[str, bool, str | None]
]
RoleExecutorFn = Callable[[SwarmMember, str, list[dict[str, Any]]], str]


def parse_model_ref(model_ref: str) -> dict[str, Any]:
    """Parse ``provider/model#variant`` (or a bare model id) into a Model.Ref."""
    ref = (model_ref or "").strip() or DEFAULT_MODEL_REF
    variant = ""
    if "#" in ref:
        ref, variant = ref.split("#", 1)
        variant = variant.strip()
    if "/" in ref:
        provider_id, model_id = ref.split("/", 1)
    else:
        provider_id, model_id = "opencode", ref
    parsed: dict[str, Any] = {"id": model_id.strip(), "providerID": provider_id.strip()}
    if variant:
        parsed["variant"] = variant
    return parsed


def parse_swarm_verdict(text: str) -> SwarmLLMVerdict | None:
    """Parse the verdict from the first non-empty line of an LLM reply."""
    for line in text.splitlines():
        cleaned = re.sub(r"^[^A-Za-z]+", "", line).strip().upper()
        if not cleaned:
            continue
        if cleaned.startswith("APPROVED"):
            return SwarmLLMVerdict.APPROVED
        if cleaned.startswith("REJECTED"):
            return SwarmLLMVerdict.REJECTED
        return None
    return None


def _discover_opencode_cli(environ: Mapping[str, str]) -> str:
    configured = environ.get("CORP_OPENCODE_BIN", "").strip()
    if configured:
        return configured
    for name in ("opencode", "opencode-cli", "opencode-cli.exe"):
        found = shutil.which(name)
        if found:
            return found
    local_app_data = environ.get("LOCALAPPDATA") or os.environ.get("LOCALAPPDATA", "")
    candidates = [
        Path(local_app_data)
        / "Programs"
        / "ai.opencode.desktop"
        / "resources"
        / "opencode-cli.exe",
        Path.home() / ".opencode" / "bin" / "opencode",
        Path("/usr/local/bin/opencode"),
    ]
    for candidate in candidates:
        if str(candidate) and candidate.is_file():
            return str(candidate)
    return ""


def _resolve_enabled(environ: Mapping[str, str]) -> bool:
    raw = environ.get("CORP_SWARM_LLM", "").strip().lower()
    if raw in {"0", "off", "false", "no"}:
        return False
    if raw in {"1", "on", "true", "yes"}:
        return True
    if environ.get("PYTEST_CURRENT_TEST"):
        return False
    return bool(environ.get("OPENCODE_SESSION_ID"))


def _resolve_timeout(environ: Mapping[str, str]) -> float:
    try:
        value = float(environ.get("CORP_SWARM_LLM_TIMEOUT_S", ""))
    except (TypeError, ValueError):
        return 30.0
    return max(5.0, min(120.0, value))


def resolve_swarm_llm_settings(
    environ: Mapping[str, str] | None = None,
) -> SwarmLLMSettings:
    """Resolve settings from the environment (auto = inside the harness only)."""
    env: Mapping[str, str] = os.environ if environ is None else environ
    return SwarmLLMSettings(
        enabled=_resolve_enabled(env),
        model_ref=env.get("CORP_SWARM_MODEL", "").strip() or DEFAULT_MODEL_REF,
        cli_path=_discover_opencode_cli(env),
        timeout_s=_resolve_timeout(env),
    )


def _redact_outbound(text: str) -> str:
    redacted = text
    for _rule_name, pattern in CanonicalSecretScanner().patterns:
        redacted = pattern.sub("***REDACTED***", redacted)
    return redacted


def _bounded(text: str, limit: int) -> str:
    return " ".join(text.split())[:limit]


def _build_prompt(
    member: SwarmMember,
    prompt: str,
    tool_records: list[dict[str, Any]],
    deterministic_output: str,
) -> str:
    contract = _bounded(_redact_outbound(member.role_contract), _CONTRACT_LIMIT)
    target = _bounded(_redact_outbound(prompt), _TARGET_LIMIT)
    evidence = _bounded(_redact_outbound(deterministic_output), _EVIDENCE_LIMIT)
    tools = _bounded(_redact_outbound(json.dumps(tool_records, default=str)), _TOOLS_LIMIT)
    return (
        f"You are the `{member.role}` role in a code-review swarm. "
        "Judge only the target and the deterministic evidence below; "
        "do not invent findings that the evidence does not support.\n"
        f"Role contract:\n{contract}\n\n"
        f"Target:\n{target}\n\n"
        f"Deterministic evidence:\n{evidence}\n\n"
        f"MCP tool records:\n{tools}\n\n"
        "Reply with the first line exactly APPROVED or REJECTED, "
        "then one short sentence of justification grounded in the evidence."
    )


def _extract_text(response: dict[str, Any]) -> str:
    data = response.get("data")
    if isinstance(data, dict) and isinstance(data.get("text"), str):
        return data["text"]
    if isinstance(response.get("text"), str):
        return response["text"]
    choices = response.get("choices")
    if isinstance(choices, list) and choices:
        message = choices[0].get("message") if isinstance(choices[0], dict) else None
        if isinstance(message, dict) and isinstance(message.get("content"), str):
            return message["content"]
    raise SwarmLLMTransportError("unrecognized-generate-response-shape")


def default_opencode_transport(
    payload: dict[str, Any], settings: SwarmLLMSettings
) -> dict[str, Any]:
    """Call the local OpenCode service through its bundled CLI (shell=False)."""
    cli = settings.cli_path.strip()
    if not cli:
        raise SwarmLLMTransportError("opencode-cli-not-discovered")
    try:
        completed = subprocess.run(
            [cli, "api", "post", _GENERATE_PATH, "--data", json.dumps(payload)],
            capture_output=True,
            text=True,
            timeout=settings.timeout_s,
            shell=False,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise SwarmLLMTransportError(f"timeout:{settings.timeout_s:g}s") from None
    except OSError as exc:
        raise SwarmLLMTransportError(f"os-error:{type(exc).__name__}") from None
    stdout = (completed.stdout or "").strip()
    try:
        parsed = json.loads(stdout) if stdout else {}
    except json.JSONDecodeError:
        raise SwarmLLMTransportError(f"invalid-json:rc={completed.returncode}") from None
    if completed.returncode != 0 or "_tag" in parsed:
        tag = str(parsed.get("_tag") or "error")
        reason = str(parsed.get("reason") or parsed.get("message") or f"rc={completed.returncode}")
        status = str(parsed.get("status") or "")
        raise SwarmLLMTransportError(f"{tag}:{reason}:{status}".strip(":"))
    if not isinstance(parsed, dict):
        raise SwarmLLMTransportError("unrecognized-generate-response-shape")
    return parsed


def _rationale(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    body = " ".join(lines[1:]) if len(lines) > 1 else (lines[0] if lines else "")
    return _bounded(body, _RATIONALE_LIMIT) or "no rationale supplied"


def _fallback_output(member: SwarmMember, output: str, ok: bool, err: str | None) -> str:
    if ok:
        return f"FALLBACK_DETERMINISTIC:OK [{member.role}] {output}"
    return f"FALLBACK_DETERMINISTIC:FAIL:{err or 'deterministic failure'} | {output}"


def _emit_fallback(reason: str) -> None:
    emit_fallback_event(
        component="orchestrator.swarm_llm",
        primary="opencode_generate_text",
        fallback="deterministic-analyzer",
        reason=reason[:300],
        action_required="LLM swarm unavailable; deterministic evidence used instead",
    )


def build_swarm_llm_executor(
    *,
    deterministic: DeterministicAnalyzer,
    settings: SwarmLLMSettings,
    transport: Transport | None = None,
) -> RoleExecutorFn:
    """Build a RoleExecutor that judges deterministic evidence with an LLM."""

    def _executor(member: SwarmMember, prompt: str, tool_records: list[dict[str, Any]]) -> str:
        det_output, det_ok, det_err = deterministic(member, prompt, tool_records)
        payload = {
            "prompt": _build_prompt(member, prompt, tool_records, det_output),
            "model": parse_model_ref(settings.model_ref),
        }
        active_transport = transport if transport is not None else default_opencode_transport
        try:
            text = _extract_text(active_transport(payload, settings))
        except SwarmLLMTransportError as exc:
            _emit_fallback(exc.reason)
            return _fallback_output(member, det_output, det_ok, det_err)
        except Exception as exc:  # noqa: BLE001 - injected transports may raise anything
            _emit_fallback(f"{type(exc).__name__}: {exc}")
            return _fallback_output(member, det_output, det_ok, det_err)

        verdict = parse_swarm_verdict(text)
        if verdict is None:
            _emit_fallback("unparseable-verdict")
            return _fallback_output(member, det_output, det_ok, det_err)

        rationale = _rationale(text)
        if verdict is SwarmLLMVerdict.APPROVED and det_ok:
            return f"LLM:APPROVED [{member.role} model={settings.model_ref}] {rationale}"
        if verdict is SwarmLLMVerdict.APPROVED:
            return (
                f"LLM:REJECTED [{member.role}] deterministic hard failure "
                f"vetoes LLM approval ({det_err or 'deterministic failure'}); "
                f"LLM said: {rationale}"
            )
        return (
            f"LLM:REJECTED [{member.role} model={settings.model_ref}] {rationale} "
            f"| evidence: {_bounded(det_output, 300)}"
        )

    return _executor


def build_swarm_llm_executor_for(
    coordinator: SwarmCoordinator,
    *,
    settings: SwarmLLMSettings | None = None,
    transport: Transport | None = None,
) -> RoleExecutorFn | None:
    """Return the LLM gate executor for a coordinator, or None when disabled."""
    resolved = settings if settings is not None else resolve_swarm_llm_settings()
    if not resolved.enabled:
        return None
    return build_swarm_llm_executor(
        deterministic=coordinator._execute_deterministic_role,
        settings=resolved,
        transport=transport,
    )


def gate_executor_for(
    coordinator: SwarmCoordinator,
    *,
    settings: SwarmLLMSettings | None = None,
    transport: Transport | None = None,
) -> RoleExecutorFn:
    """Gate executor: LLM-backed when enabled, deterministic gate executor otherwise."""
    llm_executor = build_swarm_llm_executor_for(coordinator, settings=settings, transport=transport)
    return llm_executor if llm_executor is not None else coordinator.default_gate_executor()


def run_gate_swarm_review(
    workspace_path: str | Path,
    advisory: GateAdvisoryReport,
    topic: str,
) -> GateAdvisoryReport:
    """Attach a multi-perspective swarm consensus to a Gate advisory (IMP-0067/IMP-0078).

    Extracted from ``AutonomousEngineeringGraph._run_swarm_review`` so the
    structural budget of the graph module keeps shrinking (ADR-061 ratchet)
    while the gate wiring gains the LLM executor resolution in one place.
    """
    try:
        from corporate_engineer.orchestrator.swarm import SwarmCoordinator

        coordinator = SwarmCoordinator(workspace_path=workspace_path)
        coordinator.role_executor = gate_executor_for(coordinator)
        review = coordinator.run_consensus(
            target_description=topic,
            reviewer_roles=["architect", "security-reviewer", "tdd-guide"],
        )
    except Exception as exc:  # noqa: BLE001
        return advisory.model_copy(
            update={
                "swarm_executed": False,
                "swarm_consensus_summary": f"swarm error: {type(exc).__name__}: {exc}",
            }
        )

    consensus = review.aggregated_consensus
    if review.skipped_tasks > 0 or consensus.startswith("REJECTED"):
        outcome = SwarmGateOutcome.REJECTED
    elif consensus.startswith("APPROVED"):
        outcome = SwarmGateOutcome.APPROVED
    else:
        outcome = SwarmGateOutcome.INSUFFICIENT

    update: dict[str, Any] = {
        "swarm_executed": bool(review.results),
        "swarm_outcome": outcome,
        "swarm_consensus_summary": consensus[:300],
        "swarm_roles_skipped": review.skipped_tasks,
    }
    if outcome == SwarmGateOutcome.REJECTED:
        update["recommended_action"] = (
            HumanGateAction.DENY if review.skipped_tasks > 0 else HumanGateAction.REPROMPT
        )
    return advisory.model_copy(update=update)
