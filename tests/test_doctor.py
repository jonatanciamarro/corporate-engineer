"""
tests/test_doctor.py - Shift-Left TDD Suite for IMP-0048 (ADR-041).

Validates:
1. Frozen Pydantic v2 DTOs: DoctorCheckStatus, RemediationScope, DoctorCheckResult,
   EnvironmentDoctorReport, and AnticipationPlan.doctor_summary.
2. EnvironmentDoctor closed-loop Probe -> Safe-Scope Remediate -> Re-Verify -> Circuit Breaker
   (cache) without hot-path retry storms or unauthorized system-wide mutations.
3. Escalation to SYSTEM_MUTATION + FallbackEvent on stderr when SAFE_LOCAL repair cannot recover.
4. ONNXNLIDecisionEngine DLL directory registration, Qwen2 CausalLM position_ids/past_key_values
   feed construction, and explicit fallback when encountering an uncalibrated CausalLM vocab head.
5. Auto-wiring: exports in __all__, CLI `doctor [--fix]`, MCP read-only `env_doctor`,
   ProactiveAnticipator.doctor_summary, and ContextAwarePromptRefiner mapping.
"""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import pytest
from pydantic import ValidationError

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent


def test_resolve_node_binary_prefers_path(monkeypatch) -> None:
    """A node on PATH wins over fallback locations."""
    from corporate_engineer.quality import doctor

    monkeypatch.setattr(doctor.shutil, "which", lambda name: r"C:\nodejs\node.exe")
    assert doctor._resolve_node_binary([]) == r"C:\nodejs\node.exe"


def test_resolve_node_binary_falls_back_to_known_install(monkeypatch, tmp_path) -> None:
    """Node installed but absent from the process PATH must still be found."""
    from corporate_engineer.quality import doctor

    fake_node = tmp_path / "node.exe"
    fake_node.write_text("", encoding="utf-8")
    monkeypatch.setattr(doctor.shutil, "which", lambda name: None)
    assert doctor._resolve_node_binary([fake_node]) == str(fake_node)


def test_mcp_wrapper_check_passes_with_resolved_node(monkeypatch) -> None:
    """The doctor must not warn when node is resolvable outside PATH."""
    from corporate_engineer.quality import doctor

    monkeypatch.setattr(
        doctor, "_resolve_node_binary", lambda candidates=None: r"C:\nodejs\node.exe"
    )
    result = doctor.EnvironmentDoctor(workspace_root=WORKSPACE_ROOT)._check_mcp_wrapper()
    assert result.status == doctor.DoctorCheckStatus.PASS
    assert "node.exe" in result.detail


# =============================================================================
# 1. DTO Contracts & Exports
# =============================================================================


def test_doctor_dto_contracts_frozen() -> None:
    """EnvironmentDoctor DTOs and AnticipationPlan.doctor_summary must be frozen."""
    from corporate_engineer.models import (
        AnticipationPlan,
        AnticipationStep,
        DoctorCheckResult,
        DoctorCheckStatus,
        EnvironmentDoctorReport,
        RemediationScope,
    )

    check = DoctorCheckResult(
        check_id="onnx_runtime",
        name="ONNX Runtime DLLs",
        status=DoctorCheckStatus.FIXED,
        scope=RemediationScope.SAFE_LOCAL,
        auto_remediated=True,
        detail="Installed msvc-runtime in .venv",
    )
    assert check.auto_remediated is True
    with pytest.raises(ValidationError):
        check.status = DoctorCheckStatus.FAIL  # type: ignore[misc]

    report = EnvironmentDoctorReport(
        workspace_root="/tmp/repo",
        overall_status="REMEDIATED",
        checks=[check],
        auto_fixed_count=1,
    )
    assert report.overall_status == "REMEDIATED"
    with pytest.raises(ValidationError):
        report.auto_fixed_count = 99  # type: ignore[misc]

    plan = AnticipationPlan(
        raw_prompt="test",
        step_immediate_1=AnticipationStep(step_index=1, phase="TDD", action="test"),
        step_subsequent_2=AnticipationStep(step_index=2, phase="IMPLEMENT", action="impl"),
        doctor_summary="ENV:OK",
    )
    assert plan.doctor_summary == "ENV:OK"
    with pytest.raises(ValidationError):
        plan.doctor_summary = "MUTATED"  # type: ignore[misc]


# =============================================================================
# 2. Closed-Loop Probe -> Safe-Scope Remediate -> Re-Verify
# =============================================================================


def test_environment_doctor_probe_detects_missing_onnx_and_auto_remediates_safely(
    tmp_path: Path,
) -> None:
    """Doctor must report fixable gap when fix=False and auto-remediate+reverify when fix=True."""
    from corporate_engineer.models import DoctorCheckStatus, RemediationScope
    from corporate_engineer.quality.doctor import EnvironmentDoctor, clear_doctor_cache

    clear_doctor_cache()
    installed_packages: list[list[str]] = []
    import_state = {"fixed": False}

    def _fake_pip(packages: list[str]) -> tuple[bool, str]:
        installed_packages.append(packages)
        import_state["fixed"] = True
        return True, "Successfully installed msvc-runtime"

    def _fake_probe_onnx() -> tuple[bool, str]:
        if import_state["fixed"]:
            return True, "onnxruntime 1.32.0 loaded"
        return False, "ImportError: DLL load failed while importing onnxruntime_pybind11_state"

    doctor = EnvironmentDoctor(workspace_root=tmp_path, pip_installer=_fake_pip)
    with patch.object(doctor, "_probe_onnx_import", side_effect=_fake_probe_onnx):
        dry_report = doctor.run(fix=False, use_cache=False)
        assert installed_packages == []
        onnx_check = next(c for c in dry_report.checks if c.check_id == "onnx_runtime")
        assert onnx_check.status in (DoctorCheckStatus.WARN, DoctorCheckStatus.FAIL)
        assert onnx_check.scope == RemediationScope.SAFE_LOCAL
        assert len(dry_report.pending_safe_fixes) >= 1

        fixed_report = doctor.run(fix=True, use_cache=False)
        assert installed_packages == [["msvc-runtime"]]
        onnx_fixed = next(c for c in fixed_report.checks if c.check_id == "onnx_runtime")
        assert onnx_fixed.status == DoctorCheckStatus.FIXED
        assert onnx_fixed.auto_remediated is True
        assert fixed_report.auto_fixed_count >= 1
        assert fixed_report.overall_status == "REMEDIATED"


def test_environment_doctor_escalates_to_system_mutation_when_safe_fix_fails(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """When SAFE_LOCAL repair cannot resolve DLL failure, escalate to SYSTEM_MUTATION and log."""
    from corporate_engineer.models import DoctorCheckStatus
    from corporate_engineer.quality.doctor import EnvironmentDoctor, clear_doctor_cache

    clear_doctor_cache()
    doctor = EnvironmentDoctor(
        workspace_root=tmp_path,
        pip_installer=lambda _pkgs: (False, "offline network blocked"),
    )
    with patch.object(
        doctor,
        "_probe_onnx_import",
        return_value=(False, "ImportError: DLL load failed: msvcp140.dll"),
    ):
        report = doctor.run(fix=True, use_cache=False)

    cap = capsys.readouterr()
    assert cap.out == ""
    assert "fallback_triggered" in cap.err
    onnx_check = next(c for c in report.checks if c.check_id == "onnx_runtime")
    assert onnx_check.status == DoctorCheckStatus.FAIL
    assert len(report.pending_system_mutations) >= 1
    assert report.overall_status == "DEGRADED"


def test_environment_doctor_uses_cache_and_handles_chaos_pip_timeout(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """Cache avoids repeated probes; Chaos CHAOS-001 handles pip_installer TimeoutError cleanly."""
    from corporate_engineer.quality.doctor import EnvironmentDoctor, clear_doctor_cache

    clear_doctor_cache()
    probe_calls = 0

    def _counting_probe() -> tuple[bool, str]:
        nonlocal probe_calls
        probe_calls += 1
        return True, "onnxruntime ok"

    doctor = EnvironmentDoctor(workspace_root=tmp_path)
    with patch.object(doctor, "_probe_onnx_import", side_effect=_counting_probe):
        doctor.run(fix=False, use_cache=True)
        doctor.run(fix=False, use_cache=True)
    assert probe_calls == 1

    # Chaos: pip_installer raises TimeoutError
    def _timeout_pip(_pkgs: list[str]) -> tuple[bool, str]:
        raise TimeoutError("pip timed out")

    chaos_doc = EnvironmentDoctor(workspace_root=tmp_path, pip_installer=_timeout_pip)
    with patch.object(
        chaos_doc,
        "_probe_onnx_import",
        return_value=(False, "ImportError: DLL load failed"),
    ):
        report = chaos_doc.run(fix=True, use_cache=False)
    assert report.overall_status == "DEGRADED"
    assert "fallback_triggered" in capsys.readouterr().err


# =============================================================================
# 3. ONNX CausalLM Signature & Explicit Uncalibrated Head Fallback
# =============================================================================


def test_nli_engine_handles_causallm_inputs_and_flags_uncalibrated_vocab_head() -> None:
    """ONNXNLIDecisionEngine must supply position_ids/past_key_values and reject vocab heads."""
    from corporate_engineer.system_one.nli_engine import (
        ONNXNLIDecisionEngine,
        register_windows_dll_directories,
    )
    from corporate_engineer.telemetry import capture_fallback_events

    # Must run safely without error on all platforms
    registered = register_windows_dll_directories()
    assert isinstance(registered, list)

    mock_session = MagicMock()
    mock_session.get_inputs.return_value = [
        SimpleNamespace(name="input_ids", shape=["batch_size", "seq"]),
        SimpleNamespace(name="attention_mask", shape=["batch_size", "seq"]),
        SimpleNamespace(name="position_ids", shape=["batch_size", "seq"]),
        SimpleNamespace(name="past_key_values.0.key", shape=["batch_size", 2, "past_seq", 64]),
    ]
    # Simulate CausalLM vocab head (2000 logits > 16 NLI classes)
    mock_session.run.return_value = [[[0.1] * 2000]]

    mock_tok = MagicMock()
    mock_tok.encode.return_value = SimpleNamespace(
        ids=[1, 2, 3], attention_mask=[1, 1, 1], type_ids=[0, 0, 0]
    )

    engine = ONNXNLIDecisionEngine(
        fallback_to_heuristic=True, session=mock_session, tokenizer=mock_tok
    )
    feed = engine._build_feed_dict(mock_session, [1, 2, 3], [1, 1, 1], [0, 0, 0])
    assert "position_ids" in feed
    assert "past_key_values.0.key" in feed

    with capture_fallback_events() as events:
        dec = engine.decide_choice("Escrever testes pytest", ["architect", "tdd-guide"])

    assert dec.engine_name == "heuristic-fallback"
    assert dec.fallback_reason is not None and "CausalLM" in dec.fallback_reason
    assert len(events) == 1
    assert "CausalLM" in events[0].reason


# =============================================================================
# 4. Auto-Wiring: Exports, Refiner, CLI `doctor`, MCP `env_doctor`, Anticipator
# =============================================================================


def test_doctor_auto_wiring_cli_mcp_and_anticipator(tmp_path: Path) -> None:
    """Verify EnvironmentDoctor is wired across __all__, PromptRefiner, CLI, MCP, and Anticipator."""
    import corporate_engineer
    import corporate_engineer.quality as quality_pkg
    from corporate_engineer.mcp.server import CorporateEngineerMCPServer
    from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator
    from corporate_engineer.prompt.refiner import ContextAwarePromptRefiner
    from corporate_engineer.quality.doctor import EnvironmentDoctor

    assert corporate_engineer.EnvironmentDoctor is EnvironmentDoctor
    assert quality_pkg.EnvironmentDoctor is EnvironmentDoctor
    assert (
        "src/corporate_engineer/quality/doctor.py"
        in (ContextAwarePromptRefiner.DOMAIN_KEYWORDS["quality"]["modules"])
    )

    # MCP server exposes read-only env_doctor tool
    server = CorporateEngineerMCPServer(workspace_root=WORKSPACE_ROOT, allow_mutations=False)
    tools = {t["name"]: t for t in server.list_tools()}
    assert "env_doctor" in tools

    resp = server.handle_request(
        {
            "jsonrpc": "2.0",
            "id": 77,
            "method": "tools/call",
            "params": {"name": "env_doctor", "arguments": {}},
        }
    )
    assert resp is not None and "error" not in resp
    payload = json.loads(resp["result"]["content"][0]["text"])
    assert "overall_status" in payload
    assert "checks" in payload

    # CLI `doctor --format json`
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "corporate_engineer.cli",
            "doctor",
            "--workspace",
            str(tmp_path),
            "--format",
            "json",
        ],
        capture_output=True,
        text=True,
        cwd=str(WORKSPACE_ROOT),
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, f"CLI doctor failed: {proc.stderr}"
    cli_data = json.loads(proc.stdout)
    assert cli_data["overall_status"] in {"HEALTHY", "REMEDIATED", "DEGRADED"}

    # ProactiveAnticipator attaches doctor_summary
    anticipator = ProactiveAnticipator(workspace_path=WORKSPACE_ROOT)
    plan = anticipator.anticipate("Verificar ambiente e dependencias onnx")
    assert plan.doctor_summary != ""
