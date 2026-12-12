"""
DELIVER phase executor extracted from ``PipelinePhaseExecutor`` (IMP-0070 / ADR-061).

Keeps the structural budget honest: the delivery logic (git auth preflight, PR URL
resolution and optional PR creation) is self-contained and preserves the exact
side-effect order of the original ``run_pipeline`` tail.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from corporate_engineer.models import RunExecutionReport, RunExecutionStatus

if TYPE_CHECKING:
    from corporate_engineer.orchestrator.graph import AutonomousEngineeringGraph

__all__ = ["DeliveryPhaseExecutor"]


class DeliveryPhaseExecutor:
    """Runs the Corp-Pipeline DELIVER phase on behalf of the graph (IMP-0070)."""

    def __init__(self, graph: AutonomousEngineeringGraph) -> None:
        self.graph = graph

    def run_delivery_phase(
        self,
        *,
        current_prompt: str,
        details: dict[str, Any],
        warnings: list[str],
        dry_run: bool,
        auto_deliver: bool,
        create_pr: bool,
        allow_web_auth: bool,
        is_simulated: bool,
        duration: float,
        checkpoints_created: list[str],
    ) -> RunExecutionReport:
        """Run the DELIVER phase (git auth preflight, PR URL, optional PR creation)."""
        if auto_deliver:
            self.graph.state = self.graph.state.model_copy(update={"needs_human_approval": False})

        pr_url, delivery = self._run_git_delivery(
            dry_run=dry_run,
            create_pr=create_pr,
            auto_deliver=auto_deliver,
            allow_web_auth=allow_web_auth,
            warnings=warnings,
        )
        details["delivery"] = delivery
        details["pr_url"] = pr_url

        final_status = (
            RunExecutionStatus.DRY_RUN_SIMULATED if dry_run else RunExecutionStatus.SUCCESS
        )
        final_phase = (
            "AUDIT"
            if is_simulated and self.graph.state.phase == "DELIVER"
            else self.graph.state.phase
        )
        return RunExecutionReport(
            ticket_id=self.graph.task.ticket_id,
            task_description=current_prompt,
            status=final_status,
            final_phase=final_phase,
            iterations=self.graph.state.iteration_count,
            checkpoints_created=checkpoints_created,
            refined_plan=self.graph.state.plan,
            test_files=self.graph.state.test_files,
            code_changes_count=len(self.graph.state.code_changes),
            audit_passed=True,
            is_simulated=is_simulated,
            warnings=warnings,
            duration_seconds=duration,
            dry_run=dry_run,
            details=details,
        )

    def _run_git_delivery(
        self,
        *,
        dry_run: bool,
        create_pr: bool,
        auto_deliver: bool,
        allow_web_auth: bool,
        warnings: list[str],
    ) -> tuple[str | None, dict[str, Any]]:
        """Auth preflight -> PR URL -> optional PR creation, preserving the original order.

        Auth runs BEFORE the push so automatic delivery never pushes a branch it
        cannot open a PR for. Existing gh sessions (keyring) are reused; the
        browser OAuth flow needs explicit consent.
        """
        delivery: dict[str, Any] = {"auth": "skipped", "pr_created": False}
        wants_delivery = create_pr and not dry_run and auto_deliver
        if wants_delivery:
            self._resolve_delivery_auth(delivery, allow_web_auth, warnings)
        auth_ok = delivery["auth"] != "none"
        pr_url, pr_result = self._resolve_pr_url(dry_run, auth_ok, warnings)
        if wants_delivery and auth_ok:
            created_url = self._create_pull_request(pr_result, delivery, warnings)
            if created_url:
                pr_url = created_url
        return pr_url, delivery

    def _resolve_delivery_auth(
        self,
        delivery: dict[str, Any],
        allow_web_auth: bool,
        warnings: list[str],
    ) -> str:
        """Resolve GitHub auth for automatic delivery (never raises)."""
        from corporate_engineer import git_utils

        try:
            auth = git_utils.ensure_github_auth(
                self.graph.workspace_path, allow_web_login=allow_web_auth
            )
        except Exception as exc:  # noqa: BLE001
            delivery["reason"] = f"auth error: {exc}"
            auth = "none"
        delivery["auth"] = auth
        if auth == "none":
            warnings.append(
                "GitHub auth unavailable: run `gh auth login` or pass --allow-web-auth."
            )
        return auth

    def _resolve_pr_url(
        self,
        dry_run: bool,
        auth_ok: bool,
        warnings: list[str],
    ) -> tuple[str | None, dict[str, Any] | None]:
        """Compute the PR URL (pushing first when allowed) and the raw PR result."""
        from corporate_engineer import git_utils

        pr_url: str | None = None
        pr_result: dict[str, Any] | None = None
        try:
            raw_pr_result = git_utils.generate_pr_url(
                repo_path=self.graph.workspace_path,
                ensure_pushed=not dry_run and auth_ok,
            )
            if isinstance(raw_pr_result, dict):
                pr_result = raw_pr_result
                raw_url = pr_result.get("url")
                pr_url = str(raw_url) if raw_url else None
                if not pr_url:
                    warnings.append("generate_pr_url returned no PR URL; pr_url set to None.")
            elif isinstance(raw_pr_result, str) and raw_pr_result.strip():
                pr_url = raw_pr_result.strip()
            else:
                warnings.append("generate_pr_url returned empty result; pr_url set to None.")
        except Exception as exc:  # noqa: BLE001
            warnings.append(f"Failed to generate PR URL during DELIVER: {exc}")
        return pr_url, pr_result

    def _create_pull_request(
        self,
        pr_result: dict[str, Any] | None,
        delivery: dict[str, Any],
        warnings: list[str],
    ) -> str | None:
        """Create the PR through gh when delivery is authorized (never raises)."""
        from corporate_engineer import git_utils

        try:
            branch = git_utils.get_current_branch(self.graph.workspace_path)
            pr_doc = git_utils.find_pr_document(self.graph.workspace_path, branch)
            title = pr_result.get("title") if pr_result else None
            created = git_utils.create_pull_request(
                repo_path=self.graph.workspace_path,
                base="main",
                branch=branch,
                title=str(title) if title else None,
                body_file=pr_doc if pr_doc else None,
            )
            delivery.update(created)
            if created.get("url"):
                return str(created["url"])
            warnings.append(f"PR not created: {created.get('reason')}")
        except Exception as exc:  # noqa: BLE001
            delivery["reason"] = f"delivery error: {exc}"
            warnings.append(f"Automatic delivery failed: {exc}")
        return None
