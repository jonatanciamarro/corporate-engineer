"""
LLM-backed swarm role executor (IMP-0078 / ADR-064; OpenRouter opt-in IMP-0079).

Default transport is ``POST /api/experimental/generate/text`` on the running
OpenCode service, invoked through the bundled ``opencode api`` CLI (which
performs service discovery and authentication): no API key enters this
process and free-tier models answer inside the harness. With the explicit
opt-in ``CORP_SWARM_PROVIDER=openrouter`` the transport instead calls the
OpenRouter Chat Completions API with ``OPENROUTER_API_KEY`` resolved from
the environment or the workspace ``.env`` (never stored in settings/logs).
The ``coarena``/``openai-compatible`` profiles (IMP-0080) reuse the same
OpenAI-compatible HTTP core against the configured base URL/credential.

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
import threading
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Mapping
from functools import partial
from pathlib import Path
from typing import TYPE_CHECKING, Any

from corporate_engineer.models import (
    GateAdvisoryReport,
    HumanGateAction,
    SwarmGateOutcome,
    SwarmLLMSettings,
    SwarmLLMVerdict,
    SwarmMember,
    SysInitCheckResult,
    SysInitProbeStatus,
)
from corporate_engineer.quality.secret_scanner import CanonicalSecretScanner
from corporate_engineer.telemetry.fallback import emit_fallback_event

if TYPE_CHECKING:
    from corporate_engineer.orchestrator.swarm import SwarmCoordinator

__all__ = [
    "DEFAULT_COARENA_MODEL_REF",
    "DEFAULT_MODEL_REF",
    "DEFAULT_OPENROUTER_MODEL_REF",
    "SwarmLLMTransportError",
    "build_swarm_llm_executor",
    "build_swarm_llm_executor_for",
    "default_coarena_transport",
    "default_openai_compatible_transport",
    "default_opencode_transport",
    "default_openrouter_transport",
    "gate_executor_for",
    "parse_model_ref",
    "parse_swarm_verdict",
    "probe_swarm_llm_readiness",
    "resolve_openrouter_api_key",
    "resolve_swarm_llm_settings",
    "run_gate_swarm_review",
]

DEFAULT_MODEL_REF = "opencode/deepseek-v4.1-flash-free#low"
DEFAULT_OPENROUTER_MODEL_REF = "openrouter/meta/muse-ember-1.1:free"
DEFAULT_COARENA_MODEL_REF = "coarena/deepseek-v4-1-flash-1017"
_GENERATE_PATH = "/api/experimental/generate/text"
_OPENROUTER_CHAT_URL = "https://openrouter.ai/api/v1/chat/completions"
_COARENA_DEFAULT_BASE_URL = "https://coarena.ai/api/v1"
_HTTP_PROVIDERS = ("openrouter", "coarena", "openai-compatible")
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

# IMP-0097: short-lived response cache + exponential backoff on free-tier quota (HTTP 429).
_QUOTA_CACHE: dict[tuple[str, str, str], tuple[float, str]] = {}
_QUOTA_CACHE_LOCK = threading.Lock()
QUOTA_CACHE_TTL_SECONDS = 60.0
QUOTA_BACKOFF_ATTEMPTS = 3
QUOTA_BACKOFF_BASE_SECONDS = 0.5
_QUOTA_CACHE_MAX_ENTRIES = 128


def _is_quota_error(exc: Exception) -> bool:
    return "http-429" in str(exc)


def _generate_text_with_quota_backoff(
    transport: Transport,
    payload: dict[str, Any],
    settings: SwarmLLMSettings,
    *,
    sleep: Callable[[float], None] = time.sleep,
    clock: Callable[[], float] = time.monotonic,
) -> str:
    """Return generated text, cached briefly and retried on 429 with backoff (IMP-0097)."""
    transport_id = getattr(transport, "__qualname__", repr(transport))
    key = (settings.model_ref, transport_id, str(payload.get("prompt", "")))
    with _QUOTA_CACHE_LOCK:
        cached = _QUOTA_CACHE.get(key)
        if cached is not None and clock() - cached[0] < QUOTA_CACHE_TTL_SECONDS:
            return cached[1]

    delay = QUOTA_BACKOFF_BASE_SECONDS
    for attempt in range(QUOTA_BACKOFF_ATTEMPTS):
        try:
            text = _extract_text(transport(payload, settings))
        except Exception as exc:
            if not _is_quota_error(exc) or attempt == QUOTA_BACKOFF_ATTEMPTS - 1:
                raise
            sleep(delay)
            delay *= 2
            continue
        with _QUOTA_CACHE_LOCK:
            if len(_QUOTA_CACHE) >= _QUOTA_CACHE_MAX_ENTRIES:
                _QUOTA_CACHE.clear()
            _QUOTA_CACHE[key] = (clock(), text)
        return text
    raise AssertionError("unreachable: backoff loop always returns or raises")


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


def _resolve_provider(environ: Mapping[str, str]) -> str:
    """Explicit opt-in only: unknown/absent values keep the local server."""
    raw = environ.get("CORP_SWARM_PROVIDER", "").strip().lower()
    return raw if raw in _HTTP_PROVIDERS else "opencode"


def _default_model_ref(provider: str, environ: Mapping[str, str]) -> str:
    if provider == "openrouter":
        return DEFAULT_OPENROUTER_MODEL_REF
    if provider == "coarena":
        slug = environ.get("COARENA_MODEL", "").strip() or "deepseek-v4-1-flash-1017"
        return f"coarena/{slug}"
    if provider == "openai-compatible":
        return "openai-compatible/"
    return DEFAULT_MODEL_REF


def _parse_dotenv_file(env_file: Path) -> dict[str, str]:
    try:
        lines = env_file.read_text(encoding="utf-8", errors="ignore").splitlines()
    except OSError:
        return {}
    values: dict[str, str] = {}
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        name, _, value = stripped.partition("=")
        cleaned = value.strip().strip('"').strip("'")
        key = name.strip()
        if key and cleaned and key not in values:
            values[key] = cleaned
    return values


def _load_workspace_dotenv(start: Path) -> dict[str, str]:
    """First ``.env`` found walking up from ``start`` (bounded depth)."""
    for parent in [start, *start.parents][:6]:
        env_file = parent / ".env"
        if env_file.is_file():
            return _parse_dotenv_file(env_file)
    return {}


def resolve_swarm_llm_settings(
    environ: Mapping[str, str] | None = None,
) -> SwarmLLMSettings:
    """Resolve settings from the environment (auto = inside the harness only).

    With no explicit ``environ`` (production calls), the workspace ``.env``
    supplies defaults underneath the process environment, so putting
    ``CORP_SWARM_PROVIDER=openrouter`` + the key in ``.env`` is enough.
    An explicit mapping (tests) is used verbatim and never reads files.
    """
    if environ is None:
        merged = _load_workspace_dotenv(Path.cwd())
        merged.update({k: v for k, v in os.environ.items() if v != ""})
        env: Mapping[str, str] = merged
    else:
        env = environ
    provider = _resolve_provider(env)
    default_ref = _default_model_ref(provider, env)
    return SwarmLLMSettings(
        enabled=_resolve_enabled(env),
        provider=provider,
        model_ref=env.get("CORP_SWARM_MODEL", "").strip() or default_ref,
        cli_path=_discover_opencode_cli(env),
        timeout_s=_resolve_timeout(env),
    )


def probe_swarm_llm_readiness(
    workspace_root: str | Path = ".",
    environ: Mapping[str, str] | None = None,
) -> SysInitCheckResult:
    """Report LLM executor readiness without network calls or secret values (IMP-0121)."""
    t0 = time.perf_counter()
    root = Path(workspace_root)
    if environ is None:
        settings = resolve_swarm_llm_settings()
        env: Mapping[str, str] = dict(os.environ)
    else:
        settings = resolve_swarm_llm_settings(environ)
        env = environ

    provider = settings.provider
    if provider == "openrouter":
        key_configured = bool(resolve_openrouter_api_key(environ=env, cwd=root))
    elif provider == "coarena":
        key_configured = bool(_env_or_dotenv("COARENA_API_KEY", env, root))
    elif provider == "openai-compatible":
        key_configured = bool(
            _env_or_dotenv("CORP_SWARM_API_KEY", env, root)
            or _env_or_dotenv("OPENROUTER_API_KEY", env, root)
        )
    else:
        # Local OpenCode server: no API key ever enters the Python process.
        key_configured = True

    if not key_configured:
        status = SysInitProbeStatus.WARN
        detail = f"{provider} provider without API key; gates fall back deterministically"
        remediation = f"Configure the {provider} API key in the environment or .env"
    elif not settings.enabled:
        status = SysInitProbeStatus.PASS
        detail = f"LLM executor disabled (deterministic fallback); provider={provider}"
        remediation = ""
    else:
        status = SysInitProbeStatus.PASS
        detail = (
            f"LLM executor ready: provider={provider}, model={settings.model_ref}, "
            f"timeout={settings.timeout_s:.0f}s"
        )
        remediation = ""

    return SysInitCheckResult(
        probe_id="swarm_llm",
        name="Swarm LLM Executor",
        status=status,
        duration_ms=round((time.perf_counter() - t0) * 1000, 2),
        detail=detail,
        evidence={
            "provider": provider,
            "enabled": settings.enabled,
            "key_configured": key_configured,
            "model_ref": settings.model_ref,
            "timeout_s": settings.timeout_s,
        },
        remediation_action=remediation,
    )


def _dotenv_value(start: Path, key: str) -> str:
    """First ``KEY=VALUE`` found walking up from ``start`` (bounded depth)."""
    for parent in [start, *start.parents][:6]:
        env_file = parent / ".env"
        if env_file.is_file():
            value = _parse_dotenv_file(env_file).get(key, "")
            if value:
                return value
    return ""


def resolve_openrouter_api_key(
    environ: Mapping[str, str] | None = None,
    cwd: str | Path | None = None,
) -> str:
    """Resolve the OpenRouter key from the environment, then workspace ``.env``.

    The key never enters settings DTOs or logs; callers use it only to build
    the Authorization header of a single request.
    """
    env: Mapping[str, str] = os.environ if environ is None else environ
    direct = env.get("OPENROUTER_API_KEY", "").strip()
    if direct:
        return direct
    start = Path(cwd) if cwd is not None else Path.cwd()
    return _dotenv_value(start, "OPENROUTER_API_KEY")


def _provider_slug(model_ref: str, provider: str) -> str:
    """Model slug for an HTTP provider: strip its ``<provider>/`` prefix."""
    ref = (model_ref or "").strip().split("#", 1)[0]
    prefix = f"{provider}/"
    if ref.startswith(prefix):
        return ref[len(prefix) :]
    return ref


def _openrouter_slug(model_ref: str) -> str:
    return _provider_slug(model_ref, "openrouter") or DEFAULT_OPENROUTER_MODEL_REF.removeprefix(
        "openrouter/"
    )


def _env_or_dotenv(
    name: str,
    environ: Mapping[str, str] | None,
    cwd: str | Path | None,
) -> str:
    """Value from the effective environment, else the workspace ``.env``."""
    env: Mapping[str, str] = os.environ if environ is None else environ
    direct = env.get(name, "").strip()
    if direct:
        return direct
    start = Path(cwd) if cwd is not None else Path.cwd()
    return _dotenv_value(start, name)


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
    request_payload = {
        "prompt": str(payload.get("prompt", "")),
        "model": parse_model_ref(str(payload.get("model_ref") or settings.model_ref)),
    }
    try:
        completed = subprocess.run(
            [cli, "api", "post", _GENERATE_PATH, "--data", json.dumps(request_payload)],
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


def _openai_compatible_transport(
    payload: dict[str, Any],
    settings: SwarmLLMSettings,
    *,
    url: str,
    api_key: str,
    label: str,
    opener: Callable[..., Any] | None = None,
) -> dict[str, Any]:
    """POST one chat completion to an OpenAI-compatible endpoint (stdlib)."""
    if not url:
        raise SwarmLLMTransportError(f"{label}:base-url-not-configured")
    if not api_key:
        raise SwarmLLMTransportError(f"{label}:api-key-not-configured")
    slug = _provider_slug(str(payload.get("model_ref") or settings.model_ref), settings.provider)
    if not slug:
        raise SwarmLLMTransportError(f"{label}:model-not-configured")
    body = {
        "model": slug,
        "messages": [{"role": "user", "content": str(payload.get("prompt", ""))}],
    }
    request = urllib.request.Request(
        url,
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
            "User-Agent": "corporate-engineer-swarm/0.1",
            "X-OpenRouter-Title": "corporate-engineer",
        },
        method="POST",
    )
    open_fn = opener if opener is not None else urllib.request.urlopen
    try:
        with open_fn(request, timeout=settings.timeout_s) as response:
            raw = response.read()
    except urllib.error.HTTPError as exc:
        raise SwarmLLMTransportError(f"{label}:http-{exc.code}") from None
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise SwarmLLMTransportError(f"{label}:transport-{type(exc).__name__}") from None
    text_raw = raw.decode("utf-8", errors="replace") if isinstance(raw, bytes) else str(raw)
    try:
        parsed = json.loads(text_raw) if text_raw.strip() else {}
    except json.JSONDecodeError:
        raise SwarmLLMTransportError(f"{label}:invalid-json") from None
    if not isinstance(parsed, dict):
        raise SwarmLLMTransportError(f"{label}:unrecognized-response-shape")
    return parsed


def default_openrouter_transport(
    payload: dict[str, Any],
    settings: SwarmLLMSettings,
    *,
    opener: Callable[..., Any] | None = None,
    environ: Mapping[str, str] | None = None,
    cwd: str | Path | None = None,
) -> dict[str, Any]:
    """Call OpenRouter Chat Completions (opt-in IMP-0079) via stdlib urllib."""
    api_key = resolve_openrouter_api_key(environ=environ, cwd=cwd)
    return _openai_compatible_transport(
        payload,
        settings,
        url=_OPENROUTER_CHAT_URL,
        api_key=api_key,
        label="openrouter",
        opener=opener,
    )


def _chat_completions_url(base_url: str) -> str:
    return f"{base_url.rstrip('/')}/chat/completions" if base_url else ""


def default_coarena_transport(
    payload: dict[str, Any],
    settings: SwarmLLMSettings,
    *,
    opener: Callable[..., Any] | None = None,
    environ: Mapping[str, str] | None = None,
    cwd: str | Path | None = None,
) -> dict[str, Any]:
    """Call the Coarena OpenAI-compatible API (opt-in IMP-0080) via stdlib."""
    base_url = (
        _env_or_dotenv("CORP_SWARM_BASE_URL", environ, cwd)
        or _env_or_dotenv("COARENA_OPENAI_BASE_URL", environ, cwd)
        or _COARENA_DEFAULT_BASE_URL
    )
    api_key = _env_or_dotenv("COARENA_API_KEY", environ, cwd)
    return _openai_compatible_transport(
        payload,
        settings,
        url=_chat_completions_url(base_url),
        api_key=api_key,
        label="coarena",
        opener=opener,
    )


def default_openai_compatible_transport(
    payload: dict[str, Any],
    settings: SwarmLLMSettings,
    *,
    opener: Callable[..., Any] | None = None,
    environ: Mapping[str, str] | None = None,
    cwd: str | Path | None = None,
) -> dict[str, Any]:
    """Call a generic OpenAI-compatible endpoint (requires CORP_SWARM_BASE_URL)."""
    base_url = _env_or_dotenv("CORP_SWARM_BASE_URL", environ, cwd)
    api_key = _env_or_dotenv("CORP_SWARM_API_KEY", environ, cwd) or _env_or_dotenv(
        "OPENROUTER_API_KEY", environ, cwd
    )
    return _openai_compatible_transport(
        payload,
        settings,
        url=_chat_completions_url(base_url),
        api_key=api_key,
        label="openai-compatible",
        opener=opener,
    )


def _rationale(text: str) -> str:
    lines = [line.strip() for line in text.splitlines() if line.strip()]
    body = " ".join(lines[1:]) if len(lines) > 1 else (lines[0] if lines else "")
    return _bounded(body, _RATIONALE_LIMIT) or "no rationale supplied"


def _fallback_output(member: SwarmMember, output: str, ok: bool, err: str | None) -> str:
    if ok:
        return f"FALLBACK_DETERMINISTIC:OK [{member.role}] {output}"
    return f"FALLBACK_DETERMINISTIC:FAIL:{err or 'deterministic failure'} | {output}"


def _emit_fallback(reason: str, primary: str = "opencode_generate_text") -> None:
    emit_fallback_event(
        component="orchestrator.swarm_llm",
        primary=primary,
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
            "model_ref": settings.model_ref,
        }
        if transport is not None:
            active_transport = transport
        elif settings.provider in _HTTP_PROVIDERS:
            active_transport = {
                "openrouter": default_openrouter_transport,
                "coarena": default_coarena_transport,
                "openai-compatible": default_openai_compatible_transport,
            }[settings.provider]
        else:
            active_transport = default_opencode_transport
        primary = f"{settings.provider}_generate_text"
        try:
            text = _generate_text_with_quota_backoff(active_transport, payload, settings)
        except SwarmLLMTransportError as exc:
            _emit_fallback(exc.reason, primary=primary)
            return _fallback_output(member, det_output, det_ok, det_err)
        except Exception as exc:  # noqa: BLE001 - injected transports may raise anything
            _emit_fallback(f"{type(exc).__name__}: {exc}", primary=primary)
            return _fallback_output(member, det_output, det_ok, det_err)

        verdict = parse_swarm_verdict(text)
        if verdict is None:
            _emit_fallback("unparseable-verdict", primary=primary)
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
    active_transport = transport
    if active_transport is None and resolved.provider in _HTTP_PROVIDERS:
        wrapper = {
            "openrouter": default_openrouter_transport,
            "coarena": default_coarena_transport,
            "openai-compatible": default_openai_compatible_transport,
        }[resolved.provider]
        active_transport = partial(wrapper, cwd=coordinator.workspace_path)
    return build_swarm_llm_executor(
        deterministic=coordinator._execute_deterministic_role,
        settings=resolved,
        transport=active_transport,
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
