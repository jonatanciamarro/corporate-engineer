"""
Corporate Autonomous Software Engineer.
Open-source enterprise agent framework for resilient and auditable software delivery.
"""

from corporate_engineer.eval.fixer import ASTSelfHealingFixer
from corporate_engineer.git_utils import (
    generate_pr_url,
    is_branch_pushed,
    push_branch_to_remote,
)
from corporate_engineer.mcp.server import CorporateEngineerMCPServer
from corporate_engineer.orchestrator.adversarial import (
    AdversarialLoopCoordinator,
    AdversarialRedTeam,
    ArchitectureTranscender,
    ChaosMatrixExecutor,
    ProbeRunner,
)
from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator
from corporate_engineer.orchestrator.frontier_advisor import FrontierStaffAdvisorEngine
from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph
from corporate_engineer.orchestrator.staff_mentor import StaffMentorEngine
from corporate_engineer.orchestrator.sysinit import UniversalSysInitEngine
from corporate_engineer.quality.contract_enforcer import ContractEnforcer
from corporate_engineer.quality.doctor import (
    EnvironmentDoctor,
    register_windows_dll_directories,
)
from corporate_engineer.quality.gate import QualityGateRunner
from corporate_engineer.quality.reality_auditor import RealityAuditEngine
from corporate_engineer.quality.secret_scanner import CanonicalSecretScanner
from corporate_engineer.quality.surgical_runner import SurgicalTestRunner
from corporate_engineer.quality.wiring_auditor import CapabilityWiringAuditor
from corporate_engineer.rag.cached_ast_indexer import CachedASTCodebaseIndexer
from corporate_engineer.rag.impact import BlastRadiusAnalyzer
from corporate_engineer.system_one.nli_engine import clear_onnx_runtime_cache
from corporate_engineer.system_one.repo_extractor import RepoDatasetExtractor
from corporate_engineer.telemetry.fallback import emit_fallback_event

__version__ = "0.1.0"

__all__ = [
    "ASTSelfHealingFixer",
    "AdversarialLoopCoordinator",
    "AdversarialRedTeam",
    "ArchitectureTranscender",
    "AutonomousEngineeringGraph",
    "BlastRadiusAnalyzer",
    "CachedASTCodebaseIndexer",
    "CanonicalSecretScanner",
    "CapabilityWiringAuditor",
    "ChaosMatrixExecutor",
    "ContractEnforcer",
    "CorporateEngineerMCPServer",
    "EnvironmentDoctor",
    "FrontierStaffAdvisorEngine",
    "ProactiveAnticipator",
    "ProbeRunner",
    "QualityGateRunner",
    "RealityAuditEngine",
    "RepoDatasetExtractor",
    "StaffMentorEngine",
    "SurgicalTestRunner",
    "UniversalSysInitEngine",
    "__version__",
    "clear_onnx_runtime_cache",
    "emit_fallback_event",
    "generate_pr_url",
    "is_branch_pushed",
    "push_branch_to_remote",
    "register_windows_dll_directories",
]
