"""tests/test_sprint4_governance_eval.py - Shift-Left TDD Suite for Sprint 4.

Covers:
- IMP-0088: backlog registry drift (IMPLEMENTED entry whose branch is merged).
- IMP-0095: NLI calibration utility (Platt/isotonic).
- IMP-0096: eval drift check against the ADR-062 baseline.
- IMP-0098: swarm live smoke skips without a key and replays the fixture.
"""

from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path

import pytest

from corporate_engineer.quality.contract_enforcer import ContractEnforcer, ContractSeverity


def _run_git(args: list[str], cwd: Path) -> None:
    subprocess.run(["git", *args], cwd=str(cwd), check=True, capture_output=True, text=True)


def _git_repo(tmp_path: Path) -> Path:
    _run_git(["init", "-q", "-b", "main"], tmp_path)
    _run_git(["config", "user.email", "test@corp.local"], tmp_path)
    _run_git(["config", "user.name", "Sprint Test"], tmp_path)
    (tmp_path / "README.md").write_text("init\n", encoding="utf-8")
    _run_git(["add", "-A"], tmp_path)
    _run_git(["commit", "-qm", "chore: init"], tmp_path)
    return tmp_path


def _write_backlog(repo: Path, entries: list[tuple[str, str, str]]) -> None:
    orchestration = repo / ".agents" / "orchestration"
    orchestration.mkdir(parents=True, exist_ok=True)
    lines = ["# Backlog", ""]
    for imp_id, status, branch in entries:
        lines += [
            f"### 🔹 {imp_id}: item",
            f"- **Status**: `{status}` (branch `{branch}`; evidência teste)",
            "",
        ]
    (orchestration / "improvement-backlog.md").write_text("\n".join(lines), encoding="utf-8")


def test_backlog_implemented_merged_branch_is_flagged(tmp_path: Path) -> None:
    """IMP-0088: IMPLEMENTED + merged branch -> WARN backlog-drift (never BLOCK)."""
    repo = _git_repo(tmp_path)
    _run_git(["checkout", "-qb", "feat/merged"], repo)
    (repo / "work.txt").write_text("work\n", encoding="utf-8")
    _run_git(["add", "-A"], repo)
    _run_git(["commit", "-qm", "feat: work"], repo)
    _run_git(["checkout", "-q", "main"], repo)
    _run_git(["merge", "-q", "--no-ff", "feat/merged", "-m", "merge"], repo)

    _write_backlog(repo, [("IMP-0999", "IMPLEMENTED", "feat/merged")])
    report = ContractEnforcer(workspace_root=repo).audit(scope="docs")

    drift = [v for v in report.violations if v.contract_id == "backlog-drift"]
    assert len(drift) == 1
    assert drift[0].severity is ContractSeverity.WARN
    assert "IMP-0999" in drift[0].detail
    assert report.passed is True


def test_backlog_unmerged_or_verified_entries_are_not_flagged(tmp_path: Path) -> None:
    """IMP-0088: unmerged branch or VERIFIED status -> no backlog-drift."""
    repo = _git_repo(tmp_path)
    _run_git(["checkout", "-qb", "feat/open"], repo)
    (repo / "open.txt").write_text("open\n", encoding="utf-8")
    _run_git(["add", "-A"], repo)
    _run_git(["commit", "-qm", "feat: open"], repo)
    _run_git(["checkout", "-q", "main"], repo)

    _write_backlog(
        repo,
        [("IMP-0998", "IMPLEMENTED", "feat/open"), ("IMP-0997", "VERIFIED", "feat/merged-old")],
    )
    report = ContractEnforcer(workspace_root=repo).audit(scope="docs")

    assert not [v for v in report.violations if v.contract_id == "backlog-drift"]


def test_contract_audit_text_shows_warnings_when_passed(capsys: pytest.CaptureFixture[str]) -> None:
    """IMP-0088: a passing audit still surfaces WARN violations in text mode."""
    from corporate_engineer.cli.commands.quality import _print_contract_report
    from corporate_engineer.models import ContractAuditReport, ContractSeverity, ContractViolation

    report = ContractAuditReport(
        workspace_root=".",
        passed=True,
        violations=[
            ContractViolation(
                contract_id="backlog-drift",
                severity=ContractSeverity.WARN,
                detail="IMP-0999 está IMPLEMENTED mas a branch já foi mergeada no HEAD.",
            )
        ],
        checked_contracts=["registry-truth"],
        duration_ms=1.0,
    )
    _print_contract_report(report)

    out = capsys.readouterr().out
    assert "Contract Audit PASS" in out
    assert "backlog-drift" in out


def test_eval_drift_flags_accuracy_divergence(tmp_path: Path) -> None:
    """IMP-0096: the latest persisted report is compared with the ADR-062 §8 baseline."""
    from corporate_engineer.eval.holdout import check_eval_drift

    adr = tmp_path / "ADR-062.md"
    adr.write_text(
        "# ADR-062\n\n## 8. Implementação\n\n"
        "| Engine | Accuracy | CI95 | ECE |\n|---|---|---|---|\n"
        "| ONNX | **90.24%** (37/41) | [80%, 98%] | 0.076 |\n"
        "| Majority | 51.22% (21/41) | [37%, 66%] | 0.488 |\n",
        encoding="utf-8",
    )
    reports = tmp_path / "evals"
    reports.mkdir()
    (reports / "eval_report_20261222T000000Z_1_abc.json").write_text(
        json.dumps({"engines": {"onnx": {"accuracy": 0.80}, "majority": {"accuracy": 0.52}}}),
        encoding="utf-8",
    )

    drift = check_eval_drift(adr, reports)

    assert len(drift) == 1
    assert "onnx" in drift[0]
    assert "90.24" in drift[0]


def test_eval_drift_skips_without_report(tmp_path: Path) -> None:
    """IMP-0096: no persisted report -> structured skip (empty list), never a crash."""
    from corporate_engineer.eval.holdout import check_eval_drift

    adr = tmp_path / "ADR-062.md"
    adr.write_text(
        "## 8. X\n\n| Engine | Accuracy |\n|---|---|\n| ONNX | 90.0% |\n", encoding="utf-8"
    )
    assert check_eval_drift(adr, tmp_path / "missing") == []


def test_calibration_reduces_ece_on_separable_data() -> None:
    """IMP-0095: Platt/isotonic must not worsen ECE on a miscalibrated but separable set."""
    from corporate_engineer.system_one.calibration import calibration_report

    probabilities = [0.9, 0.85, 0.8, 0.75, 0.3, 0.25, 0.2, 0.15] * 5
    labels = [1, 1, 1, 1, 0, 0, 0, 0] * 5
    report = calibration_report(probabilities, labels)

    assert report.samples == 40
    assert report.ece_platt <= report.ece_raw
    assert report.ece_isotonic <= report.ece_raw
    assert report.brier_isotonic <= report.brier_raw + 0.05


def test_calibration_pairs_roundtrip(tmp_path: Path) -> None:
    """IMP-0095: JSONL pairs load into parallel probability/label lists."""
    from corporate_engineer.system_one.calibration import load_calibration_pairs

    path = tmp_path / "pairs.jsonl"
    path.write_text('{"prob": 0.8, "label": 1}\n{"prob": 0.2, "label": 0}\n', encoding="utf-8")

    probabilities, labels = load_calibration_pairs(path)

    assert probabilities == [0.8, 0.2]
    assert labels == [1, 0]


OPENROUTER_FIXTURE = (
    Path(__file__).resolve().parent / "fixtures" / "openrouter_chat_completion.json"
)


def test_openrouter_fixture_replays_extract_text() -> None:
    """IMP-0098: the recorded (sanitized) fixture keeps _extract_text compatible offline."""
    from corporate_engineer.orchestrator.swarm_llm import _extract_text

    payload = json.loads(OPENROUTER_FIXTURE.read_text(encoding="utf-8"))

    assert _extract_text(payload) == "APPROVED: transporte OpenRouter verificado."


@pytest.mark.slow
@pytest.mark.allow_network
def test_swarm_live_openrouter_smoke() -> None:
    """IMP-0098: live OpenRouter smoke -- skips without a key or without explicit opt-in."""
    from corporate_engineer.models import SwarmLLMSettings
    from corporate_engineer.orchestrator.swarm_llm import (
        DEFAULT_OPENROUTER_MODEL_REF,
        _extract_text,
        default_openrouter_transport,
        resolve_openrouter_api_key,
    )

    if os.environ.get("CORP_SWARM_LIVE_SMOKE") != "1":
        pytest.skip("CORP_SWARM_LIVE_SMOKE!=1: smoke ao vivo do swarm pulado")
    if not resolve_openrouter_api_key():
        pytest.skip("OPENROUTER_API_KEY ausente: smoke ao vivo do swarm pulado")

    settings = SwarmLLMSettings(
        enabled=True, provider="openrouter", model_ref=DEFAULT_OPENROUTER_MODEL_REF
    )
    response = default_openrouter_transport(
        {"prompt": "Reply with the single word OK.", "model_ref": settings.model_ref},
        settings,
    )

    assert _extract_text(response)
