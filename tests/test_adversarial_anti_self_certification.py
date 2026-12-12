"""Shift-Left TDD: dialetica adversarial real e anti-auto-certificacao (Sprint 2 / IMP-0060).

Contratos cobertos (ADR-055):
- regras bilinques PT/EN e analise AST estrutural de blocos de codigo do plano;
- juiz semantico ligado por padrao com fallback explicito;
- separacao estrita entre hardening proposto (template) e oraculo de re-verificacao;
- proibicao de VERIFIED com 0/5 eixos definitivos ou cobertura fina;
- ChaosTestCase executavel com status honesto;
- DTOs retrocompativeis e execucao concorrente segura.
"""

from __future__ import annotations

import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from corporate_engineer.models import (
    AdversarialEvidenceKind,
    ChaosExecutionStatus,
    ChaosProbeKind,
    ChaosTestCase,
    NoulDecision,
    RedTeamAttackReport,
    RedTeamThreatCategory,
    RedTeamVerdictStatus,
    RedTeamVulnerability,
    RedTeamVulnerabilitySeverity,
    TranscendenceHardening,
    TranscendencePlan,
)
from corporate_engineer.orchestrator.adversarial import (
    AdversarialLoopCoordinator,
    AdversarialRedTeam,
    ChaosMatrixExecutor,
)

_PLAIN_PLAN = "Implementar módulo de formatação de relatórios em markdown."
_RACE_PLAN = "Iniciar pool de workers sem controle de lock."
_EN_PLAN = (
    "Start a worker pool with threads and a race condition without a lock; "
    "call subprocess without timeout; mutate a shared dict without schema validation."
)
_CODE_PLAN = """
Watchdog seguro.

```python
import subprocess
import threading


def run() -> None:
    worker = threading.Thread(target=work)
    worker.start()
    subprocess.run(["cmd"])
```
"""

_PRIVILEGE_CODE_PLAN = """
Trecho de importacao insegura.

```python
import os
import pickle

eval(user_input)
os.system(cmd)
pickle.loads(blob)
```
"""

_CONCURRENCY_INVARIANT = (
    "Todo acesso concorrente a estado compartilhado deve ser protegido por "
    "threading.RLock() e estruturas imutáveis."
)


def _concurrency_attack() -> RedTeamAttackReport:
    return RedTeamAttackReport(
        plan_id="T",
        total_vulnerabilities=1,
        vulnerabilities=[
            RedTeamVulnerability(
                id="VULN-001",
                category=RedTeamThreatCategory.CONCURRENCY,
                severity=RedTeamVulnerabilitySeverity.CRITICAL,
                title="Vulnerabilidade Crítica de Concorrência e Race Condition",
                description="Workers concorrentes sem isolamento.",
                attack_vector="Corrupção de estado compartilhado.",
                target_component="worker pool",
            )
        ],
        highest_severity=RedTeamVulnerabilitySeverity.CRITICAL,
        is_blocked=True,
        axes_report={
            "CONCURRENCY": "VULNERABLE",
            "FAULT_TOLERANCE": "UNKNOWN",
            "PRIVILEGE_MCP": "UNKNOWN",
            "NETWORK_TIMEOUTS": "UNKNOWN",
            "DATA_INTEGRITY": "UNKNOWN",
        },
        axes_unknown=["FAULT_TOLERANCE", "PRIVILEGE_MCP", "NETWORK_TIMEOUTS", "DATA_INTEGRITY"],
    )


def _template_transcendence() -> TranscendencePlan:
    return TranscendencePlan(
        plan_id="T",
        hardenings=[
            TranscendenceHardening(
                vulnerability_id="VULN-001",
                original_weakness="Vulnerabilidade Crítica de Concorrência e Race Condition",
                transcendence_strategy="Sincronização Reentrante e Concorrência Segura",
                formal_invariant=_CONCURRENCY_INVARIANT,
                resilience_mechanism="threading.RLock() + ContextVars com isolamento atômico.",
                template_generated=True,
            )
        ],
        transcended_architecture="Arquitetura endurecida.",
        structural_invariants=[_CONCURRENCY_INVARIANT],
        residual_risk="LOW",
    )


# --- 1. Regras bilinques + AST estrutural -----------------------------------


def test_bilingual_english_plan_hits_the_same_axes_as_portuguese() -> None:
    """English threat language must be understood (no UNKNOWN-by-language)."""
    report = AdversarialRedTeam(enable_semantic_judge=False).attack(plan_id="T", plan_text=_EN_PLAN)

    assert report.axes_report["CONCURRENCY"] == "VULNERABLE"
    assert report.axes_report["NETWORK_TIMEOUTS"] == "VULNERABLE"
    assert report.axes_report["DATA_INTEGRITY"] == "VULNERABLE"


def test_ast_analysis_flags_structural_risks_in_code_blocks() -> None:
    """Fenced code is parsed: Thread without Lock and subprocess without timeout."""
    report = AdversarialRedTeam(enable_semantic_judge=False).attack(
        plan_id="T", plan_text=_CODE_PLAN
    )

    assert report.axes_report["CONCURRENCY"] == "VULNERABLE"
    assert report.axes_report["NETWORK_TIMEOUTS"] == "VULNERABLE"
    assert any(finding.startswith("AST:") for finding in report.ast_findings)


def test_ast_detects_privilege_and_integrity_patterns() -> None:
    """eval/os.system and pickle.loads are structural findings, not keyword luck."""
    report = AdversarialRedTeam(enable_semantic_judge=False).attack(
        plan_id="T", plan_text=_PRIVILEGE_CODE_PLAN
    )

    assert report.axes_report["PRIVILEGE_MCP"] == "VULNERABLE"
    assert report.axes_report["DATA_INTEGRITY"] == "VULNERABLE"


def test_ast_ignores_invalid_python_without_crashing() -> None:
    """A broken code block is skipped honestly; the attack still returns."""
    report = AdversarialRedTeam(enable_semantic_judge=False).attack(
        plan_id="T", plan_text="Texto.\n```python\ndef broken(:\n```\n"
    )

    assert set(report.axes_report.values()) == {"UNKNOWN"}


# --- 2. Juiz semantico por padrao -------------------------------------------


def test_semantic_judge_is_on_by_default_with_explicit_fallback() -> None:
    """Default enables the judge; without a router it emits a FallbackEvent and keeps heuristics."""
    from corporate_engineer.telemetry.fallback import capture_fallback_events

    team = AdversarialRedTeam()
    assert team.enable_semantic_judge is True

    with capture_fallback_events() as events:
        report = team.attack(plan_id="T", plan_text=_RACE_PLAN)

    assert report.axes_report["CONCURRENCY"] == "VULNERABLE"
    assert any(
        "judge" in event.reason.lower() or "semantic" in event.reason.lower() for event in events
    )


def test_injected_judge_is_used_and_can_downgrade_a_heuristic_match() -> None:
    """An injected judge remains the highest-priority oracle."""

    class _Judge:
        engine_name = "stub-judge"

        def decide_noul(
            self, state: str, hypothesis: str, instructions: str | None = None
        ) -> NoulDecision:
            return NoulDecision(
                decision=False,
                probability=0.9,
                rationale="control present",
                engine_name=self.engine_name,
            )

    report = AdversarialRedTeam(judge_engine=_Judge()).attack(plan_id="T", plan_text=_RACE_PLAN)

    assert report.axes_report["CONCURRENCY"] == "MITIGATED"
    assert "stub-judge" in report.attack_narrative


# --- 3. Proposta x oraculo independente --------------------------------------


def test_template_hardening_cannot_self_certify() -> None:
    """A template hardening without independent evidence must stay blocked."""
    coordinator = AdversarialLoopCoordinator(
        red_team=AdversarialRedTeam(enable_semantic_judge=False)
    )
    result = coordinator.run_dialectical_loop(
        plan_id="T",
        plan_text="Pool de workers com race condition sem lock; subprocess sem timeout; dicionários mutáveis sem validação de esquema.",
        risk_level="HIGH",
        force_attack=True,
    )

    assert result.transcendence is not None
    assert result.transcendence.hardenings
    assert all(hardening.template_generated for hardening in result.transcendence.hardenings)
    assert result.re_verification is not None
    assert result.re_verification.is_blocked is True
    assert result.verdict.status != RedTeamVerdictStatus.VERIFIED


def test_re_verify_accepts_template_hardening_only_with_independent_evidence() -> None:
    """The oracle rejects the proposal's own vocabulary but accepts external evidence."""
    red_team = AdversarialRedTeam(enable_semantic_judge=False)
    plan = _template_transcendence()
    attack = _concurrency_attack()

    rejected = red_team.re_verify(plan, attack_report=attack)
    assert rejected.is_blocked is True
    assert any("evidência independente" in v.description for v in rejected.vulnerabilities)

    accepted = red_team.re_verify(
        plan,
        attack_report=attack,
        independent_evidence={
            "CONCURRENCY": ["AST: diff adiciona threading.RLock() ao estado compartilhado"]
        },
    )
    assert accepted.is_blocked is False


# --- 4. Politica de veredito ------------------------------------------------


def test_all_unknown_axes_are_never_verified() -> None:
    """5/5 UNKNOWN must yield INSUFFICIENT_EVIDENCE, not a VERIFIED seal."""
    coordinator = AdversarialLoopCoordinator(
        red_team=AdversarialRedTeam(enable_semantic_judge=False)
    )
    result = coordinator.run_dialectical_loop(
        plan_id="T", plan_text=_PLAIN_PLAN, risk_level="HIGH", force_attack=True
    )

    assert result.verdict.status == RedTeamVerdictStatus.INSUFFICIENT_EVIDENCE
    assert result.verdict.confidence_score == pytest.approx(0.0)


def test_thin_coverage_is_not_verified() -> None:
    """1/5 definitive axes (confidence 0.2) must block instead of self-certifying."""
    coordinator = AdversarialLoopCoordinator(
        red_team=AdversarialRedTeam(enable_semantic_judge=False)
    )
    result = coordinator.run_dialectical_loop(
        plan_id="T", plan_text=_RACE_PLAN, risk_level="HIGH", force_attack=True
    )

    assert result.verdict.confidence_score == pytest.approx(0.2)
    assert result.verdict.status == RedTeamVerdictStatus.HARDEN_REQUIRED


# --- 5. Chaos Matrix executavel ----------------------------------------------


def test_chaos_executor_is_honest_about_descriptive_cases(tmp_path: Path) -> None:
    """A descriptive case is never reported as executed."""
    case = ChaosTestCase(
        case_id="CHAOS-001",
        name="Injeção de Caos",
        injection_trigger="Simular timeout",
        expected_behavior="Encerrar limpo",
        tdd_scenario="test_chaos_baseline",
    )
    result = ChaosMatrixExecutor(workspace_root=tmp_path).execute(case)

    assert result.status == ChaosExecutionStatus.SKIPPED_DESCRIPTIVE


def test_chaos_executor_runs_ast_assertions(tmp_path: Path) -> None:
    """AST_ASSERTION proves a symbol exists (PASS) or is missing (FAIL)."""
    target = tmp_path / "mod.py"
    target.write_text("def alpha() -> int:\n    return 1\n", encoding="utf-8")
    executor = ChaosMatrixExecutor(workspace_root=tmp_path)
    case = ChaosTestCase(
        case_id="CHAOS-002",
        name="Símbolo presente",
        injection_trigger="Remover alpha",
        expected_behavior="alpha deve existir",
        tdd_scenario="test_alpha_exists",
        probe_kind=ChaosProbeKind.AST_ASSERTION,
        probe_target=f"{target}::alpha",
        executable=True,
    )

    assert executor.execute(case).status == ChaosExecutionStatus.EXECUTED_PASS
    missing = case.model_copy(update={"probe_target": f"{target}::beta"})
    assert executor.execute(missing).status == ChaosExecutionStatus.EXECUTED_FAIL


def test_chaos_executor_timeout_is_bounded(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    """A hung pytest node terminates as TIMEOUT instead of blocking the pipeline."""

    def _timeout(*args: object, **kwargs: object) -> object:
        raise subprocess.TimeoutExpired("pytest", 1)

    monkeypatch.setattr(
        "corporate_engineer.orchestrator.adversarial_coordination.subprocess.run", _timeout
    )
    case = ChaosTestCase(
        case_id="CHAOS-003",
        name="Nó travado",
        injection_trigger="pytest hang",
        expected_behavior="Timeout",
        tdd_scenario="test_hang",
        probe_kind=ChaosProbeKind.PYTEST_NODE,
        probe_target="tests/test_hang.py::test_hang",
        executable=True,
    )

    result = ChaosMatrixExecutor(workspace_root=tmp_path).execute(case)
    assert result.status == ChaosExecutionStatus.TIMEOUT


# --- 6. Contratos e concorrencia ---------------------------------------------


def test_new_dto_defaults_are_backward_compatible() -> None:
    """New fields keep defaults so existing callers keep working."""
    vuln = RedTeamVulnerability(
        id="VULN-X",
        category=RedTeamThreatCategory.CONCURRENCY,
        severity=RedTeamVulnerabilitySeverity.LOW,
        title="t",
        description="d",
        attack_vector="a",
    )
    assert vuln.evidence_kind == AdversarialEvidenceKind.HEURISTIC_PATTERN
    assert vuln.evidence_detail == ""

    hardening = TranscendenceHardening(
        vulnerability_id="VULN-X",
        original_weakness="w",
        transcendence_strategy="s",
        formal_invariant="i",
        resilience_mechanism="m",
    )
    assert hardening.template_generated is False

    case = ChaosTestCase(
        case_id="CHAOS-X",
        name="n",
        injection_trigger="i",
        expected_behavior="e",
        tdd_scenario="test_x",
    )
    assert case.probe_kind == ChaosProbeKind.DESCRIPTIVE
    assert case.probe_target == ""
    assert case.executable is False
    assert RedTeamVerdictStatus.INSUFFICIENT_EVIDENCE.value == "INSUFFICIENT_EVIDENCE"


def test_chaos_executor_is_wired_into_exports_cli_and_mcp() -> None:
    """The executor must be reachable: package exports, CLI flag and MCP schema."""
    import argparse

    import corporate_engineer
    from corporate_engineer.cli.commands.orchestrator import register_dialectic_parser
    from corporate_engineer.mcp.tool_specs import TOOL_SPECS
    from corporate_engineer.orchestrator import ChaosMatrixExecutor as ExportedExecutor

    assert ExportedExecutor is ChaosMatrixExecutor
    assert corporate_engineer.ChaosMatrixExecutor is ChaosMatrixExecutor

    parser = argparse.ArgumentParser()
    subparsers = parser.add_subparsers(dest="command")
    register_dialectic_parser(subparsers)
    args = parser.parse_args(["dialectic", "plano", "--execute-chaos"])
    assert args.execute_chaos is True

    spec = next(s for s in TOOL_SPECS if s.name == "dialectic")
    assert "execute_chaos" in spec.input_schema["properties"]


def test_concurrent_dialectical_runs_are_thread_safe() -> None:
    """8 concurrent dialectical loops must not corrupt shared engine state."""
    coordinator = AdversarialLoopCoordinator(
        red_team=AdversarialRedTeam(enable_semantic_judge=False)
    )

    def _run(_: int):
        return coordinator.run_dialectical_loop(
            plan_id="T", plan_text=_RACE_PLAN, risk_level="HIGH", force_attack=True
        )

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(_run, range(8)))

    assert len(results) == 8
    assert all(r.verdict.confidence_score == pytest.approx(0.2) for r in results)
    assert all(r.verdict.status == RedTeamVerdictStatus.HARDEN_REQUIRED for r in results)
