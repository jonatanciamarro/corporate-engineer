"""
Quality Gate, TDD and Secret Audit module.
"""

from corporate_engineer.quality.contract_enforcer import ContractEnforcer
from corporate_engineer.quality.data_governance import (
    ClassificationResult,
    RedactingLogFilter,
    SafeActionDecision,
    classify_text,
    evaluate_safe_action,
    load_safe_mode,
    redact_text,
)
from corporate_engineer.quality.doctor import (
    EnvironmentDoctor,
    register_windows_dll_directories,
)
from corporate_engineer.quality.gate import QualityGateRunner
from corporate_engineer.quality.gate_explainer import (
    GateExplanation,
    explain_gate_failure,
    format_gate_explanation,
)
from corporate_engineer.quality.git_hooks_installer import install_git_hooks
from corporate_engineer.quality.init_bootstrap import (
    bootstrap_repo,
)
from corporate_engineer.quality.mutation import ASTMutationEngine
from corporate_engineer.quality.phase_contract import (
    PhaseContractAuditor,
    PhaseEventRecorder,
)
from corporate_engineer.quality.pr_report import (
    PrGateReport,
    build_report,
    collect_changes,
    render_markdown,
)
from corporate_engineer.quality.reality_auditor import RealityAuditEngine
from corporate_engineer.quality.reasoning_report import (
    ReasoningReport,
    build_reasoning_report,
    render_reasoning_markdown,
)
from corporate_engineer.quality.secret_scanner import CanonicalSecretScanner
from corporate_engineer.quality.spec_scaffold import (
    scan_spec_scaffold,
    write_scaffold_stub,
)
from corporate_engineer.quality.storage_cleaner import SafeStorageCleaner
from corporate_engineer.quality.structural_budget import StructuralBudgetAuditor
from corporate_engineer.quality.surgical_runner import SurgicalTestRunner
from corporate_engineer.quality.tool_auto_healer import handle_post_tool_use
from corporate_engineer.quality.tool_security_guard import evaluate_tool_security
from corporate_engineer.quality.traceability_contracts import (
    check_encoding_hygiene,
    check_flaky_quarantine,
    check_glossary_drift,
    check_pr_evidence,
    check_spec_traceability,
    check_threat_traceability,
    check_traceability_matrix,
)
from corporate_engineer.quality.traceability_matrix import (
    RequirementTrace,
    TraceabilityGap,
    TraceabilityMatrix,
    build_traceability_matrix,
    render_traceability_markdown,
)
from corporate_engineer.quality.wiring_auditor import CapabilityWiringAuditor

__all__ = [
    "ASTMutationEngine",
    "CanonicalSecretScanner",
    "CapabilityWiringAuditor",
    "ClassificationResult",
    "ContractEnforcer",
    "EnvironmentDoctor",
    "GateExplanation",
    "PhaseContractAuditor",
    "PhaseEventRecorder",
    "PrGateReport",
    "QualityGateRunner",
    "RealityAuditEngine",
    "ReasoningReport",
    "RedactingLogFilter",
    "RequirementTrace",
    "SafeActionDecision",
    "SafeStorageCleaner",
    "StructuralBudgetAuditor",
    "SurgicalTestRunner",
    "TraceabilityGap",
    "TraceabilityMatrix",
    "bootstrap_repo",
    "build_reasoning_report",
    "build_report",
    "build_traceability_matrix",
    "check_encoding_hygiene",
    "check_flaky_quarantine",
    "check_glossary_drift",
    "check_pr_evidence",
    "check_spec_traceability",
    "check_threat_traceability",
    "check_traceability_matrix",
    "classify_text",
    "collect_changes",
    "evaluate_safe_action",
    "evaluate_tool_security",
    "explain_gate_failure",
    "format_gate_explanation",
    "handle_post_tool_use",
    "install_git_hooks",
    "load_safe_mode",
    "redact_text",
    "register_windows_dll_directories",
    "render_markdown",
    "render_reasoning_markdown",
    "render_traceability_markdown",
    "scan_spec_scaffold",
    "write_scaffold_stub",
]
