"""Shift-Left TDD: dialetica orientada a evidencia (IMP-0066 / ADR-059)."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from corporate_engineer.models import (
    AdversarialEvidenceKind,
    EvidenceRecord,
    EvidenceRecordKind,
    HardeningProbe,
    NoulDecision,
    ProbeOutcome,
    RedTeamThreatCategory,
    TranscendenceHardening,
    TranscendencePlan,
)
from corporate_engineer.orchestrator.adversarial import (
    AdversarialLoopCoordinator,
    AdversarialRedTeam,
    ArchitectureTranscender,
    ProbeRunner,
)

_RISKY_PLAN = (
    "Pool de workers com race condition sem lock; subprocess sem timeout; "
    "dicionários mutáveis sem validação de esquema."
)
_CODE_PLAN = """
Implementar watchdog.

```python
import subprocess
import threading


def run() -> None:
    worker = threading.Thread(target=work)
    worker.start()
    subprocess.run(["cmd"])
```
"""


# --- cadeia de evidencia ----------------------------------------------------


def test_attack_builds_typed_evidence_chain() -> None:
    report = AdversarialRedTeam(enable_semantic_judge=False).attack(
        plan_id="T", plan_text=_RISKY_PLAN
    )

    assert report.evidence_chain
    assert EvidenceRecordKind.HEURISTIC in {record.kind for record in report.evidence_chain}
    assert all(record.digest for record in report.evidence_chain)


def test_attack_evidence_chain_marks_ast_findings() -> None:
    report = AdversarialRedTeam(enable_semantic_judge=False).attack(
        plan_id="T", plan_text=_CODE_PLAN
    )

    ast_records = [
        record for record in report.evidence_chain if record.kind == EvidenceRecordKind.AST
    ]
    assert ast_records
    assert any("CONCURRENCY" in record.source for record in ast_records)


def test_evidence_digest_is_deterministic() -> None:
    coordinator = AdversarialLoopCoordinator(
        red_team=AdversarialRedTeam(enable_semantic_judge=False)
    )
    first = coordinator.run_dialectical_loop("T", _RISKY_PLAN, risk_level="HIGH", force_attack=True)
    second = coordinator.run_dialectical_loop(
        "T", _RISKY_PLAN, risk_level="HIGH", force_attack=True
    )

    assert first.verdict.evidence_digest
    assert first.verdict.evidence_digest == second.verdict.evidence_digest


# --- ProbeRunner ------------------------------------------------------------


def test_probe_runner_detects_red_and_green(tmp_path: Path) -> None:
    bad = tmp_path / "bad.py"
    bad.write_text(
        "import threading\n\n\ndef f() -> None:\n    threading.Thread(target=f).start()\n",
        encoding="utf-8",
    )
    good = tmp_path / "good.py"
    good.write_text(
        "import threading\n\nLOCK = threading.RLock()\n\n\ndef f() -> None:\n    with LOCK:\n        pass\n",
        encoding="utf-8",
    )
    runner = ProbeRunner(workspace_root=tmp_path)

    red = runner.run(
        HardeningProbe(vulnerability_id="V1", probe_rule="CONCURRENCY", probe_target=str(bad))
    )
    green = runner.run(
        HardeningProbe(vulnerability_id="V1", probe_rule="CONCURRENCY", probe_target=str(good))
    )

    assert red.outcome == ProbeOutcome.RED
    assert green.outcome == ProbeOutcome.GREEN


def test_probe_runner_detects_missing_timeout(tmp_path: Path) -> None:
    target = tmp_path / "net.py"
    target.write_text("import subprocess\n\nsubprocess.run(['x'])\n", encoding="utf-8")
    runner = ProbeRunner(workspace_root=tmp_path)

    assert (
        runner.run(
            HardeningProbe(
                vulnerability_id="V", probe_rule="NETWORK_TIMEOUTS", probe_target=str(target)
            )
        ).outcome
        == ProbeOutcome.RED
    )

    target.write_text("import subprocess\n\nsubprocess.run(['x'], timeout=5)\n", encoding="utf-8")
    assert (
        runner.run(
            HardeningProbe(
                vulnerability_id="V", probe_rule="NETWORK_TIMEOUTS", probe_target=str(target)
            )
        ).outcome
        == ProbeOutcome.GREEN
    )


def test_probe_runner_rejects_path_outside_workspace(tmp_path: Path) -> None:
    workspace = tmp_path / "ws"
    workspace.mkdir()
    outside = tmp_path / "outside.py"
    outside.write_text("x = 1\n", encoding="utf-8")

    result = ProbeRunner(workspace_root=workspace).run(
        HardeningProbe(vulnerability_id="V", probe_rule="CONCURRENCY", probe_target=str(outside))
    )

    assert result.outcome == ProbeOutcome.ERROR


def test_probe_runner_invalid_python_is_error(tmp_path: Path) -> None:
    target = tmp_path / "broken.py"
    target.write_text("def broken(:\n", encoding="utf-8")

    result = ProbeRunner(workspace_root=tmp_path).run(
        HardeningProbe(vulnerability_id="V", probe_rule="CONCURRENCY", probe_target=str(target))
    )

    assert result.outcome == ProbeOutcome.ERROR


# --- transcendencia e reverificacao ----------------------------------------


def test_transcend_generates_probes_from_target_files(tmp_path: Path) -> None:
    target = tmp_path / "module.py"
    target.write_text(
        "import threading\n\n\ndef f() -> None:\n    threading.Thread(target=f).start()\n",
        encoding="utf-8",
    )
    attack = AdversarialRedTeam(enable_semantic_judge=False).attack(
        plan_id="T", plan_text="Pool de workers com race condition sem lock."
    )

    plan = ArchitectureTranscender(workspace_root=tmp_path).transcend(
        "T", "plan", attack, target_files=[str(target)]
    )

    assert plan.hardenings[0].probe is not None
    assert plan.hardenings[0].probe.outcome == ProbeOutcome.RED
    assert plan.hardenings[0].probe.probe_target == str(target)


def test_transcend_without_targets_marks_probe_skipped(tmp_path: Path) -> None:
    attack = AdversarialRedTeam(enable_semantic_judge=False).attack(
        plan_id="T", plan_text="Pool de workers com race condition sem lock."
    )

    plan = ArchitectureTranscender(workspace_root=tmp_path).transcend("T", "plan", attack)

    assert plan.hardenings[0].probe is not None
    assert plan.hardenings[0].probe.outcome == ProbeOutcome.SKIPPED


def test_re_verify_accepts_red_probe_as_pending_but_rejects_missing(tmp_path: Path) -> None:
    red_team = AdversarialRedTeam(enable_semantic_judge=False)
    hardening = TranscendenceHardening(
        vulnerability_id="VULN-001",
        original_weakness="Vulnerabilidade Crítica de Concorrência e Race Condition",
        transcendence_strategy="Sincronização Reentrante",
        formal_invariant="Estado compartilhado protegido por threading.RLock()",
        resilience_mechanism="threading.RLock()",
        template_generated=True,
        probe=HardeningProbe(
            vulnerability_id="VULN-001",
            probe_rule="CONCURRENCY",
            probe_target="src/module.py",
            outcome=ProbeOutcome.RED,
            detail="Thread sem lock",
        ),
    )
    plan = TranscendencePlan(
        plan_id="T",
        hardenings=[hardening],
        transcended_architecture="Arquitetura proposta.",
        structural_invariants=["Estado compartilhado protegido por threading.RLock()"],
        residual_risk="LOW",
    )

    pending = red_team.re_verify(plan)
    assert pending.is_blocked is False

    missing = plan.model_copy(update={"hardenings": [hardening.model_copy(update={"probe": None})]})
    assert red_team.re_verify(missing).is_blocked is True


# --- curto-circuito e juiz ---------------------------------------------------


def test_second_round_short_circuits_without_new_evidence(tmp_path: Path) -> None:
    class _SpyTranscender(ArchitectureTranscender):
        def __init__(self) -> None:
            super().__init__(workspace_root=tmp_path)
            self.calls = 0

        def transcend(self, *args, **kwargs):
            self.calls += 1
            return super().transcend(*args, **kwargs)

    spy = _SpyTranscender()
    coordinator = AdversarialLoopCoordinator(
        red_team=AdversarialRedTeam(enable_semantic_judge=False), transcender=spy
    )
    result = coordinator.run_dialectical_loop(
        "T", "Pool de workers com race condition sem lock.", risk_level="HIGH", force_attack=True
    )

    assert spy.calls == 1
    assert result.verdict.iterations_completed == 1


def test_judge_never_downgrades_ast_evidence() -> None:
    class _DowngradeJudge:
        engine_name = "downgrader"

        def decide_noul(
            self, state: str, hypothesis: str, instructions: str | None = None
        ) -> NoulDecision:
            return NoulDecision(
                decision=False, probability=0.99, rationale="looks fine", engine_name="downgrader"
            )

    report = AdversarialRedTeam(judge_engine=_DowngradeJudge()).attack(
        plan_id="T", plan_text=_CODE_PLAN
    )

    assert report.axes_report["CONCURRENCY"] == "VULNERABLE"
    assert any(
        vuln.evidence_kind == AdversarialEvidenceKind.AST_STRUCTURAL
        for vuln in report.vulnerabilities
    )


# --- grafo, concorrencia e contratos ----------------------------------------


def test_graph_requires_green_probes_before_delivery() -> None:
    from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph

    green = HardeningProbe(
        vulnerability_id="V", probe_rule="CONCURRENCY", outcome=ProbeOutcome.GREEN
    )
    red = HardeningProbe(vulnerability_id="V", probe_rule="CONCURRENCY", outcome=ProbeOutcome.RED)

    assert AutonomousEngineeringGraph._probes_all_green([green]) is True
    assert AutonomousEngineeringGraph._probes_all_green([red]) is False
    assert AutonomousEngineeringGraph._probes_all_green([]) is True


def test_probe_runner_is_thread_safe(tmp_path: Path) -> None:
    target = tmp_path / "module.py"
    target.write_text(
        "import threading\n\nthreading.Thread(target=print).start()\n", encoding="utf-8"
    )
    runner = ProbeRunner(workspace_root=tmp_path)
    probe = HardeningProbe(vulnerability_id="V", probe_rule="CONCURRENCY", probe_target=str(target))

    with ThreadPoolExecutor(max_workers=8) as pool:
        outcomes = list(pool.map(lambda _: runner.run(probe).outcome, range(8)))

    assert outcomes == [ProbeOutcome.RED] * 8


def test_evidence_dto_defaults() -> None:
    record = EvidenceRecord(kind=EvidenceRecordKind.AST, source="ast", detail="thread sem lock")
    assert record.digest == ""

    probe = HardeningProbe(vulnerability_id="V", probe_rule=RedTeamThreatCategory.CONCURRENCY.value)
    assert probe.outcome == ProbeOutcome.SKIPPED
    assert probe.probe_target == ""
    assert probe.detail == ""


def test_probe_runner_and_target_files_are_wired() -> None:
    import argparse

    import corporate_engineer
    from corporate_engineer.cli.commands.orchestrator import register_dialectic_parser
    from corporate_engineer.mcp.tool_specs import TOOL_SPECS
    from corporate_engineer.orchestrator import ProbeRunner as ExportedRunner

    assert ExportedRunner is ProbeRunner
    assert corporate_engineer.ProbeRunner is ProbeRunner

    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command")
    register_dialectic_parser(subparsers)
    args = parser.parse_args(
        ["dialectic", "plano", "--target-file", "src/a.py", "--target-file", "src/b.py"]
    )
    assert args.target_files == ["src/a.py", "src/b.py"]

    spec = next(s for s in TOOL_SPECS if s.name == "dialectic")
    assert "target_files" in spec.input_schema["properties"]
