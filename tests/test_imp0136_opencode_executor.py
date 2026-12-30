from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from corporate_engineer.models import CodeDiff, RevisedPromptSpec, TaskInput
from corporate_engineer.orchestrator.code_executor import (
    CodeExecutorError,
    OpenCodeExecutor,
    OpenCodeExecutorConfig,
    collect_codediffs_from_workspace,
    resolve_code_executor,
)
from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph
from corporate_engineer.system_one.heuristic_engine import HeuristicDecisionEngine
from corporate_engineer.system_one.router import SystemOneRouter


def _router(tmp_path: Path) -> SystemOneRouter:
    return SystemOneRouter(engine=HeuristicDecisionEngine(), workspace_root=tmp_path)


def _task(tmp_path: Path) -> TaskInput:
    return TaskInput(
        ticket_id="IMP-0136",
        description="Implementar executor OpenCode no cli run",
        workspace_path=str(tmp_path),
        max_iterations=10,
    )


def _spec() -> RevisedPromptSpec:
    return RevisedPromptSpec(
        raw_prompt="x",
        target_domain="orchestrator",
        core_intent="x",
        functional_requirements=["x"],
        non_functional_requirements=["x"],
        affected_modules=["src/corporate_engineer/orchestrator/graph.py"],
        out_of_scope=[],
        tdd_test_scenarios=["t"],
        metaprompt="x",
    )


def test_req_imp_0136_01_cli_live_missing_executor_fails_early(
    capsys: pytest.CaptureFixture[str], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-IMP-0136-01: live sem executor disponivel falha cedo com acao clara."""
    from corporate_engineer.cli import main

    monkeypatch.setenv("CORP_CODE_EXECUTOR", "opencode")
    monkeypatch.setenv("CORP_OPENCODE_EXECUTOR_CMD", "definitely-missing-opencode-binary")
    ret = main(
        [
            "run",
            "--ticket",
            "IMP-0136",
            "--task",
            "teste",
            "--workspace",
            str(tmp_path),
        ]
    )
    out = capsys.readouterr().out
    assert ret == 1
    assert "Action" in out or "indisponivel" in out.lower() or "executor" in out.lower()


def test_req_imp_0136_02_fake_executor_reaches_gate2(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-IMP-0136-02: executor compativel produz CodeDiff e pipeline chega a Gate 2/DELIVER."""

    def fake_executor(target: str, spec: RevisedPromptSpec) -> list[CodeDiff]:
        return [CodeDiff(file_path="src/generated.py", new_content="x=1\n", explanation="fake")]

    graph = AutonomousEngineeringGraph(task=_task(tmp_path), router=_router(tmp_path))
    monkeypatch.setattr(
        graph.quality_runner, "run_secret_scan", lambda: {"passed": True, "findings": []}
    )
    monkeypatch.setattr(
        graph.quality_runner,
        "run_wiring_audit",
        lambda: {
            "passed": True,
            "report": {},
            "unwired_modules": [],
            "missing_test_modules": [],
            "runtime_reachability": {"passed": True},
            "strict_reachability": False,
        },
    )
    monkeypatch.setattr(
        graph.quality_runner,
        "run_tests",
        lambda **kwargs: {
            "passed": True,
            "command": "pytest",
            "exit_code": 0,
            "stdout": "ok",
            "stderr": "",
        },
    )
    report = graph.run_pipeline(
        dry_run=False,
        strict_audit=False,
        code_executor=fake_executor,
        auto_approve_gates=True,
    )

    assert report.status == "SUCCESS"
    assert report.final_phase == "DELIVER"
    assert report.is_simulated is False
    assert report.code_changes_count >= 1


def test_req_imp_0136_03_dry_run_does_not_invoke_executor(tmp_path: Path) -> None:
    """REQ-IMP-0136-03: dry-run preservado e nao invoca executor real."""
    called = {"n": 0}

    def fake_executor(target: str, spec: RevisedPromptSpec) -> list[CodeDiff]:
        called["n"] += 1
        return []

    graph = AutonomousEngineeringGraph(task=_task(tmp_path), router=_router(tmp_path))
    report = graph.run_pipeline(
        dry_run=True, strict_audit=False, code_executor=fake_executor, auto_approve_gates=True
    )

    assert report.status == "DRY_RUN_SIMULATED"
    assert called["n"] == 0


def test_req_imp_0136_04_collect_blocks_path_traversal(tmp_path: Path) -> None:
    """REQ-IMP-0136-04: path fora do workspace/traversal e bloqueado."""
    import corporate_engineer.orchestrator.code_executor as ce

    ws = tmp_path / "ws"
    ws.mkdir()
    real = ce._collect_changed_files
    ce._collect_changed_files = lambda workspace: ["../outside_imp0136.txt"]  # type: ignore[assignment]
    try:
        with pytest.raises(CodeExecutorError) as e:
            collect_codediffs_from_workspace(ws)
        assert "fora do workspace" in str(e.value)
    finally:
        ce._collect_changed_files = real  # type: ignore[assignment]


def test_req_imp_0136_05_blocks_secret_in_diff(tmp_path: Path) -> None:
    """REQ-IMP-0136-05: segredo detectado no arquivo alterado bloqueia resultado."""
    import corporate_engineer.orchestrator.code_executor as ce

    ws = tmp_path / "ws"
    ws.mkdir()
    (ws / "src").mkdir()
    f = ws / "src" / "leak.py"
    # Build fake key dynamically to avoid static secret scanners on this test source.
    fake_key = "AKIA" + "1234567890" + "ABCDEF"
    f.write_text(f"API_KEY = '{fake_key}'\n", encoding="utf-8")
    real = ce._collect_changed_files
    ce._collect_changed_files = lambda workspace: ["src/leak.py"]  # type: ignore[assignment]
    try:
        with pytest.raises(CodeExecutorError) as e:
            collect_codediffs_from_workspace(ws)
        assert "segredo" in str(e.value).lower()
    finally:
        ce._collect_changed_files = real  # type: ignore[assignment]


def test_req_imp_0136_06_timeout_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """REQ-IMP-0136-06: timeout/exit non-zero do executor falha fail-closed."""
    cfg = OpenCodeExecutorConfig(
        command=("python", "-c", "import time; time.sleep(10)"), timeout_seconds=0.01
    )
    ex = OpenCodeExecutor(cfg, tmp_path)
    with pytest.raises(CodeExecutorError) as e:
        ex("src/x.py", _spec())
    assert "timeout" in str(e.value).lower()

    def fake_run(*args, **kwargs):
        return subprocess.CompletedProcess(args=args[0], returncode=2, stdout="", stderr="boom")

    monkeypatch.setattr(subprocess, "run", fake_run)
    ex2 = OpenCodeExecutor(OpenCodeExecutorConfig(command=("fake",), timeout_seconds=5), tmp_path)
    with pytest.raises(CodeExecutorError) as e2:
        ex2("src/x.py", _spec())
    assert "exit=2" in str(e2.value) or "falhou" in str(e2.value).lower()


def test_req_imp_0136_02_resolve_default_opencode(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    """REQ-IMP-0136-02: resolve_code_executor usa opencode por default (default ligado)."""
    monkeypatch.delenv("CORP_CODE_EXECUTOR", raising=False)
    import sys
    monkeypatch.setenv("CORP_OPENCODE_EXECUTOR_CMD", sys.executable)
    ex = resolve_code_executor(workspace_root=tmp_path, executor_name=None)
    assert isinstance(ex, OpenCodeExecutor)
