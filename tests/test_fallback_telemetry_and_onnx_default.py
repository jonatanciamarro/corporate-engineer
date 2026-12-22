"""
tests/test_fallback_telemetry_and_onnx_default.py - Shift-Left TDD Suite for IMP-0047 (ADR-040).

Validates:
1. Frozen Pydantic v2 FallbackEvent DTO & extended ChoiceDecision/NoulDecision/ScoreDecision/AnticipationPlan.
2. Central telemetry/fallback.py emitting structured JSON exclusively to stderr (zero stdout pollution)
   and isolated capture_fallback_events() context manager.
3. SystemOneRouter() and `decide --engine auto` defaulting to ONNXNLIDecisionEngine with
   auto-discovery of default model paths and zero silent fallbacks across ONNX/Outlines.
4. ProactiveAnticipator & hooks_runner surfacing explicit fallback warnings within <= 300 chars.
5. Cross-platform launch_mcp.mjs, mcp_config.json, launch_mcp.py, and .agents/hooks.json
   prioritizing .venv Python and logging structured fallback JSON to stderr when degrading.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import threading
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from pydantic import ValidationError

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
PLUGIN_DIR = WORKSPACE_ROOT / ".agents" / "plugins" / "corporate-engineer"
HOOKS_JSON = WORKSPACE_ROOT / ".agents" / "hooks.json"


# =============================================================================
# 1. DTO Contracts & Telemetry Layer
# =============================================================================


def test_fallback_event_frozen_dto_and_decision_contracts() -> None:
    """FallbackEvent and extended System-One/Anticipation DTOs must be frozen and strict."""
    from corporate_engineer.models import (
        AnticipationPlan,
        AnticipationStep,
        ChoiceDecision,
        FallbackEvent,
        NoulDecision,
        ScoreDecision,
    )

    evt = FallbackEvent(
        component="system_one.onnx",
        primary="onnx-nli",
        fallback="heuristic-fallback",
        reason="tokenizer.json missing",
        action_required="Generate models/tokenizer.json",
    )
    assert evt.event == "fallback_triggered"
    assert evt.component == "system_one.onnx"
    with pytest.raises(ValidationError):
        evt.reason = "mutated"  # type: ignore[misc]

    choice = ChoiceDecision(
        choice="architect",
        confidence=0.9,
        engine_name="heuristic-fallback",
        fallback_reason="missing model",
    )
    assert choice.engine_name == "heuristic-fallback"
    assert choice.fallback_reason == "missing model"
    with pytest.raises(ValidationError):
        choice.engine_name = "mutated"  # type: ignore[misc]

    noul = NoulDecision(
        decision=True,
        probability=0.8,
        engine_name="onnx-nli",
        fallback_reason=None,
    )
    assert noul.engine_name == "onnx-nli"

    score = ScoreDecision(
        score=1,
        level="Medium",
        confidence=0.7,
        engine_name="heuristic-fallback",
        fallback_reason="missing runtime",
    )
    assert score.fallback_reason == "missing runtime"

    plan = AnticipationPlan(
        raw_prompt="test",
        step_immediate_1=AnticipationStep(step_index=1, phase="TDD", action="write test"),
        step_subsequent_2=AnticipationStep(step_index=2, phase="IMPLEMENT", action="code"),
        fallback_warnings=["[FALLBACK:system_one.onnx] missing model"],
    )
    assert len(plan.fallback_warnings) == 1
    with pytest.raises(ValidationError):
        plan.fallback_warnings = []  # type: ignore[misc]


def test_emit_fallback_event_writes_structured_json_to_stderr_not_stdout(
    capsys: pytest.CaptureFixture[str],
) -> None:
    """emit_fallback_event must emit structured JSON strictly to stderr and support capture."""
    from corporate_engineer.telemetry import (
        capture_fallback_events,
        emit_fallback_event,
        format_fallback_tag,
    )

    with capture_fallback_events() as captured:
        evt = emit_fallback_event(
            component="system_one.onnx",
            primary="onnx-nli",
            fallback="heuristic-fallback",
            reason="ONNX model missing",
            action_required="Export ONNX model",
        )

    io_cap = capsys.readouterr()
    assert io_cap.out == ""
    stderr_lines = [line for line in io_cap.err.splitlines() if line.strip()]
    assert len(stderr_lines) >= 1
    parsed = json.loads(stderr_lines[-1])
    assert parsed["event"] == "fallback_triggered"
    assert parsed["component"] == "system_one.onnx"
    assert parsed["primary"] == "onnx-nli"
    assert parsed["fallback"] == "heuristic-fallback"
    assert parsed["reason"] == "ONNX model missing"
    assert parsed["action_required"] == "Export ONNX model"

    assert len(captured) == 1
    assert captured[0] == evt
    tag = format_fallback_tag(captured)
    assert "FALLBACK" in tag


def test_chaos_concurrent_capture_fallback_events_isolation() -> None:
    """Chaos CHAOS-001: concurrent capture_fallback_events contexts must remain isolated."""
    from corporate_engineer.telemetry import capture_fallback_events, emit_fallback_event

    results: dict[str, list[str]] = {}

    def _worker(tag: str) -> None:
        with capture_fallback_events() as local_events:
            emit_fallback_event(
                component=f"comp.{tag}",
                primary="a",
                fallback="b",
                reason=f"reason-{tag}",
            )
            results[tag] = [e.reason for e in local_events]

    t1 = threading.Thread(target=_worker, args=("t1",))
    t2 = threading.Thread(target=_worker, args=("t2",))
    t1.start()
    t2.start()
    t1.join()
    t2.join()

    assert results["t1"] == ["reason-t1"]
    assert results["t2"] == ["reason-t2"]


# =============================================================================
# 2. ONNX Default in SystemOneRouter & Zero Silent Fallbacks
# =============================================================================


def test_system_one_router_defaults_to_onnx_nli_with_observable_fallback(
    capsys: pytest.CaptureFixture[str],
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """SystemOneRouter() must default to ONNXNLIDecisionEngine and log fallbacks visibly."""
    from corporate_engineer.system_one.nli_engine import ONNXNLIDecisionEngine
    from corporate_engineer.system_one.router import SystemOneRouter
    from corporate_engineer.telemetry import capture_fallback_events

    monkeypatch.chdir(tmp_path)
    router = SystemOneRouter()
    assert isinstance(router.engine, ONNXNLIDecisionEngine)
    assert router.engine.fallback_to_heuristic is True

    with capture_fallback_events() as events:
        choice = router.route_agent("Escrever testes pytest")
        noul = router.assess_risk("Alterar models.py")
        report = router.triage_quality_gate(prompt="Auditar segurança", diff="")

    captured = capsys.readouterr()
    assert captured.out == ""
    assert len(events) >= 3
    assert any("onnx" in line.lower() for line in captured.err.splitlines())
    assert choice.engine_name == "heuristic-fallback"
    assert choice.fallback_reason is not None and len(choice.fallback_reason) > 0
    assert noul.engine_name == "heuristic-fallback"
    assert noul.fallback_reason is not None and len(noul.fallback_reason) > 0
    assert report.engine_name == "heuristic-fallback"
    assert report.fallback_reason is not None and len(report.fallback_reason) > 0


def test_onnx_engine_auto_discovers_model_paths_and_logs_all_transitions(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """ONNXNLIDecisionEngine() auto-discovers models/*.onnx and logs every fallback transition."""
    from corporate_engineer.system_one.nli_engine import ONNXNLIDecisionEngine
    from corporate_engineer.system_one.outlines_engine import OutlinesDecisionEngine
    from corporate_engineer.telemetry import capture_fallback_events

    models_dir = tmp_path / "models"
    models_dir.mkdir(parents=True)
    (models_dir / "model_int8.onnx").write_bytes(b"dummy-onnx")
    monkeypatch.chdir(tmp_path)

    default_engine = ONNXNLIDecisionEngine()
    assert default_engine.model_path == Path("models/model_int8.onnx")

    # Missing tokenizer.json when onnxruntime is simulated available must emit fallback event
    fake_ort = MagicMock()
    with patch.dict("sys.modules", {"onnxruntime": fake_ort}):
        engine = ONNXNLIDecisionEngine(fallback_to_heuristic=True)
        with capture_fallback_events() as events:
            c = engine.decide_choice("Teste", ["architect", "tdd-guide"])
            n = engine.decide_noul("Teste", "Risco")
            s = engine.decide_score("Teste", ["Low", "High"])
            r = engine.evaluate("Teste", {})

    assert len(events) == 4
    assert c.engine_name == "heuristic-fallback"
    assert n.engine_name == "heuristic-fallback"
    assert s.engine_name == "heuristic-fallback"
    assert r.engine_name == "heuristic-fallback"
    assert any("tokenizer.json" in (ev.reason + ev.action_required) for ev in events)

    # Outlines fallback must also emit structured fallback event
    with patch.dict("sys.modules", {"outlines": None}):
        outlines_eng = OutlinesDecisionEngine(fallback_to_heuristic=True)
        with capture_fallback_events() as out_events:
            out_choice = outlines_eng.decide_choice("Teste", ["architect", "tdd-guide"])
            out_noul = outlines_eng.decide_noul("Teste", "Risco")
            out_score = outlines_eng.decide_score("Teste", ["Low", "High"])
            out_rep = outlines_eng.evaluate("Teste", {})

    assert len(out_events) == 4
    assert out_choice.engine_name == "heuristic-fallback"
    assert out_choice.fallback_reason is not None
    assert out_noul.engine_name == "heuristic-fallback"
    assert out_score.engine_name == "heuristic-fallback"
    assert out_rep.engine_name == "heuristic-fallback"

    io_cap = capsys.readouterr()
    assert io_cap.out == ""
    assert "fallback_triggered" in io_cap.err


def test_cli_decide_auto_uses_onnx_and_surfaces_fallback_on_stderr(tmp_path: Path) -> None:
    """`decide --engine auto --format json` must keep stdout valid JSON and log fallback to stderr."""
    proc = subprocess.run(
        [
            sys.executable,
            "-m",
            "corporate_engineer.cli",
            "decide",
            "Escrever testes unitarios pytest",
            "--engine",
            "auto",
            "--format",
            "json",
        ],
        capture_output=True,
        text=True,
        cwd=str(tmp_path),
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, f"CLI decide failed: {proc.stderr}"
    payload = json.loads(proc.stdout)
    assert payload["choice"] in {
        "architect",
        "tdd-guide",
        "code-reviewer",
        "python-reviewer",
        "security-reviewer",
        "rag-pipeline-reviewer",
        "build-error-resolver",
        "refactor-cleaner",
    }
    assert payload["engine_name"] in {"onnx-nli", "heuristic-fallback"}
    if payload["engine_name"] == "heuristic-fallback":
        assert payload["fallback_reason"]
        assert "fallback_triggered" in proc.stderr


# =============================================================================
# 3. ProactiveAnticipator & PreInvocation Hook Observability
# =============================================================================


def test_proactive_anticipator_and_pre_invocation_surface_fallback_warnings(
    tmp_path: Path,
) -> None:
    """ProactiveAnticipator and PreInvocation hook must surface fallback warnings without breaking <=300 limit."""
    from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator
    from corporate_engineer.orchestrator.hooks_runner import generate_pre_invocation_hook_output

    src_dir = tmp_path / "src" / "corporate_engineer"
    src_dir.mkdir(parents=True)
    (src_dir / "__init__.py").write_text("", encoding="utf-8")

    with patch(
        "corporate_engineer.system_one.nli_engine.ONNXNLIDecisionEngine._check_availability",
        return_value=False,
    ):
        anticipator = ProactiveAnticipator(workspace_path=tmp_path)
        plan = anticipator.anticipate("Implementar fallback observavel no orchestrator")
        md = anticipator.format_markdown(plan)

        assert len(plan.fallback_warnings) >= 1
        assert "FALLBACK" in md

        hook_out = generate_pre_invocation_hook_output(
            {"lastUserInput": "Implementar fallback observavel", "invocationNum": 1},
            workspace_root=tmp_path,
        )
        msg = hook_out["injectSteps"][0]["systemMessage"]["systemMessage"]
        assert len(msg) <= 300
        assert "FALLBACK" in msg or "CORP-PIPELINE" in msg


# =============================================================================
# 4. Cross-Platform MCP Wrapper & Hooks Prioritizing .venv
# =============================================================================


def test_mcp_wrapper_launch_mcp_mjs_and_hooks_json_prioritize_venv(tmp_path: Path) -> None:
    """mcp_config.json must use node + launch_mcp.mjs and .agents/hooks.json must prioritize .venv."""
    wrapper_mjs = PLUGIN_DIR / "launch_mcp.mjs"
    assert wrapper_mjs.is_file(), f"Missing Node MCP wrapper: {wrapper_mjs}"

    mcp_data = json.loads((PLUGIN_DIR / "mcp_config.json").read_text(encoding="utf-8"))
    server_cfg = mcp_data["mcpServers"]["corporate-engineer-mcp"]
    assert server_cfg["command"] == "node"
    assert server_cfg["args"][0] == "launch_mcp.mjs"

    # Verify hooks.json prioritizes .venv before py/python3/python
    hooks_data = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))
    orch = hooks_data["corp-pipeline-orchestrator"]
    session_cmd = orch["SessionStart"][0]["command"]
    assert ".venv" in session_cmd
    assert session_cmd.index(".venv") < session_cmd.index("run_hook.py")

    node_bin = shutil.which("node")
    assert node_bin is not None, "node must be installed to run launch_mcp.mjs"

    # Real stdio handshake through node launch_mcp.mjs
    reqs = "\n".join(
        [
            json.dumps(
                {
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {"protocolVersion": "2024-11-05", "capabilities": {}},
                }
            ),
            json.dumps({"jsonrpc": "2.0", "method": "notifications/initialized"}),
            json.dumps({"jsonrpc": "2.0", "id": 2, "method": "tools/list"}),
        ]
    )
    proc = subprocess.run(
        [node_bin, str(wrapper_mjs), *server_cfg["args"][1:]],
        cwd=str(PLUGIN_DIR),
        input=reqs + "\n",
        capture_output=True,
        text=True,
        timeout=60,
        check=False,
    )
    assert proc.returncode == 0, f"launch_mcp.mjs failed: {proc.stderr}"
    responses = [json.loads(line) for line in proc.stdout.splitlines() if line.strip()]
    assert len(responses) == 2
    assert any(t["name"] == "staff_brief" for t in responses[1]["result"]["tools"])

    # Chaos: fake repo without .venv must emit structured fallback JSON to stderr from launch_mcp.mjs
    fake_plugin = tmp_path / ".agents" / "plugins" / "corporate-engineer"
    fake_plugin.mkdir(parents=True)
    shutil.copy2(wrapper_mjs, fake_plugin / "launch_mcp.mjs")
    (fake_plugin / "launch_mcp.py").write_text(
        'import sys; print(\'{"jsonrpc":"2.0","id":1,"result":{"ok":true}}\')\n',
        encoding="utf-8",
    )
    # Hermetic PATH (IMP-0085): the fallback `python` must resolve to this test
    # interpreter regardless of the ambient PATH of the machine running the suite.
    chaos_env = {
        **os.environ,
        "PATH": os.pathsep.join([str(Path(sys.executable).parent), os.environ.get("PATH", "")]),
    }
    chaos_proc = subprocess.run(
        [node_bin, str(fake_plugin / "launch_mcp.mjs")],
        cwd=str(fake_plugin),
        env=chaos_env,
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert chaos_proc.returncode == 0, f"Chaos launch_mcp.mjs failed: {chaos_proc.stderr}"
    assert json.loads(chaos_proc.stdout.strip())["result"]["ok"] is True
    assert "fallback_triggered" in chaos_proc.stderr
