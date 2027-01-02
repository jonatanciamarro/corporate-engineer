"""
CLI Argument Parser Builder.
Constructs the central ArgumentParser by registering domain command parsers.
"""

from __future__ import annotations

import argparse

from corporate_engineer.cli.commands.advisor import register_gate_advise_parser
from corporate_engineer.cli.commands.data_governance import register_data_governance_parser
from corporate_engineer.cli.commands.evaluation import (
    register_eval_drift_parser,
    register_eval_holdout_parser,
)
from corporate_engineer.cli.commands.gate_explain import register_gate_explain_parser
from corporate_engineer.cli.commands.init import register_init_parser
from corporate_engineer.cli.commands.interview_coach import register_interview_coach_parser
from corporate_engineer.cli.commands.learn import register_learn_parser
from corporate_engineer.cli.commands.lora import register_lora_parser
from corporate_engineer.cli.commands.mcp import register_mcp_parser
from corporate_engineer.cli.commands.orchestrator import (
    register_anticipate_parser,
    register_dag_parser,
    register_dialectic_parser,
    register_run_parser,
    register_swarm_parser,
)
from corporate_engineer.cli.commands.pr import register_pr_parser
from corporate_engineer.cli.commands.pr_report import register_pr_report_parser
from corporate_engineer.cli.commands.prompt import register_prompt_parser
from corporate_engineer.cli.commands.quality import (
    register_audit_parser,
    register_clean_parser,
    register_doctor_parser,
    register_fix_parser,
    register_test_surgical_parser,
)
from corporate_engineer.cli.commands.rag import (
    register_blast_radius_parser,
    register_eval_parser,
    register_index_parser,
)
from corporate_engineer.cli.commands.reasoning_report import register_reasoning_report_parser
from corporate_engineer.cli.commands.spec_scaffold import register_spec_scaffold_parser
from corporate_engineer.cli.commands.staff_brief import register_staff_brief_parser
from corporate_engineer.cli.commands.sysinit import register_sysinit_parser
from corporate_engineer.cli.commands.system_one import (
    register_benchmark_parser,
    register_dataset_parser,
    register_decide_parser,
)
from corporate_engineer.cli.commands.telemetry import register_telemetry_parser
from corporate_engineer.cli.commands.traceability import register_traceability_parser


def build_parser() -> argparse.ArgumentParser:
    """Build and return the top-level corporate-engineer argument parser."""
    parser = argparse.ArgumentParser(
        prog="corporate-engineer",
        description="Autonomous Corporate Software Engineer - Open Source Enterprise Framework",
    )
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Command registrations across domain modules
    register_run_parser(subparsers)
    register_index_parser(subparsers)
    register_audit_parser(subparsers)
    register_dag_parser(subparsers)
    register_mcp_parser(subparsers)
    register_pr_parser(subparsers)
    register_eval_parser(subparsers)
    register_blast_radius_parser(subparsers)
    register_telemetry_parser(subparsers)
    register_test_surgical_parser(subparsers)
    register_decide_parser(subparsers)
    register_dataset_parser(subparsers)
    register_fix_parser(subparsers)
    register_clean_parser(subparsers)
    register_doctor_parser(subparsers)
    register_gate_explain_parser(subparsers)
    register_benchmark_parser(subparsers)
    register_swarm_parser(subparsers)
    register_prompt_parser(subparsers)
    register_lora_parser(subparsers)
    register_anticipate_parser(subparsers)
    register_dialectic_parser(subparsers)
    register_staff_brief_parser(subparsers)
    register_gate_advise_parser(subparsers)
    register_eval_holdout_parser(subparsers)
    register_eval_drift_parser(subparsers)
    register_spec_scaffold_parser(subparsers)
    register_init_parser(subparsers)
    register_pr_report_parser(subparsers)
    register_reasoning_report_parser(subparsers)
    register_data_governance_parser(subparsers)
    register_interview_coach_parser(subparsers)
    register_learn_parser(subparsers)
    register_traceability_parser(subparsers)
    register_sysinit_parser(subparsers)

    return parser
