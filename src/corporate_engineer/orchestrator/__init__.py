"""
Orchestrator Finite State Machine and Graph lifecycle management.
"""

from corporate_engineer.orchestrator.adversarial import (
    AdversarialLoopCoordinator,
    AdversarialRedTeam,
    ArchitectureTranscender,
    ChaosMatrixExecutor,
    ProbeRunner,
)
from corporate_engineer.orchestrator.anticipator import ProactiveAnticipator
from corporate_engineer.orchestrator.code_executor import (
    CodeExecutorError,
    OpenCodeExecutor,
    OpenCodeExecutorConfig,
    resolve_code_executor,
)
from corporate_engineer.orchestrator.delivery_phases import DeliveryPhaseExecutor
from corporate_engineer.orchestrator.frontier_advisor import FrontierStaffAdvisorEngine
from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph, ExecutionGraph
from corporate_engineer.orchestrator.graph_phases import (
    AuditLoopOutcome,
    GatePhaseOutcome,
    PipelinePhaseExecutor,
    PlanningPhaseOutcome,
)
from corporate_engineer.orchestrator.hooks_runner import generate_pre_invocation_hook_output
from corporate_engineer.orchestrator.interview_coach import (
    InterviewPlan,
    build_interview_plan,
    render_interview_plan,
)
from corporate_engineer.orchestrator.learning_engine import (
    LearningReport,
    build_learning_report,
    render_learning_report,
)
from corporate_engineer.orchestrator.mentor_layers import (
    MentorGuidance,
    build_guidance_from_brief,
    render_mentor_guidance,
)
from corporate_engineer.orchestrator.mentor_profiles import (
    KnowledgeProfile,
    select_knowledge_profile,
)
from corporate_engineer.orchestrator.staff_mentor import StaffMentorEngine
from corporate_engineer.orchestrator.swarm import SwarmCoordinator
from corporate_engineer.orchestrator.swarm_llm import (
    SwarmLLMTransportError,
    resolve_swarm_llm_settings,
)
from corporate_engineer.orchestrator.sysinit import UniversalSysInitEngine

__all__ = [
    "AdversarialLoopCoordinator",
    "AdversarialRedTeam",
    "ArchitectureTranscender",
    "AuditLoopOutcome",
    "AutonomousEngineeringGraph",
    "ChaosMatrixExecutor",
    "CodeExecutorError",
    "DeliveryPhaseExecutor",
    "ExecutionGraph",
    "FrontierStaffAdvisorEngine",
    "GatePhaseOutcome",
    "InterviewPlan",
    "KnowledgeProfile",
    "LearningReport",
    "MentorGuidance",
    "OpenCodeExecutor",
    "OpenCodeExecutorConfig",
    "PipelinePhaseExecutor",
    "PlanningPhaseOutcome",
    "ProactiveAnticipator",
    "ProbeRunner",
    "StaffMentorEngine",
    "SwarmCoordinator",
    "SwarmLLMTransportError",
    "UniversalSysInitEngine",
    # Facade module kept for the historical import surface (IMP-0073 split);
    # it defines no symbol of its own, so the AST wiring oracle needs the name.
    "adversarial",
    "build_guidance_from_brief",
    "build_interview_plan",
    "build_learning_report",
    "generate_pre_invocation_hook_output",
    "render_interview_plan",
    "render_learning_report",
    "render_mentor_guidance",
    "resolve_code_executor",
    "resolve_swarm_llm_settings",
    "select_knowledge_profile",
]
