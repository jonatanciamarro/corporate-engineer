---
description: Run the full Corp-Pipeline graph (phases 0->6, Red Team, Transcendence, Re-Verification, Gates 1/2 with frontier advisor + Staff Mentor, TDD, Implementation, Pre-Flight, Delivery) for a task.
---
# Full Corp-Pipeline Execution (`/pipeline`)

Execute the complete autonomous engineering graph for the task passed as `<TASK>` (with an optional `<TICKET>`).

## 1. Phase 0 (ordered)
1. **Prompt Refiner** on the user input (`ContextAwarePromptRefiner` / `REF:`).
2. **Context injection**: read `state.md` and `AGENTS.md`, then run `sysinit` / `doctor` and check git/workspace.
3. **`o-que-voce-faria`**: run the Staff+ × PhD diagnosis (`frontier-staff-advisor` / `frontier_advise`) over the original + refined prompt and the injected context before planning or interviewing the user.

## 2. Run the Real FSM (no theater)
The graph is `AutonomousEngineeringGraph` (fases `0 -> 1 -> 1.5 -> 1.6 -> 1.7 -> Gate 1 -> 2 -> 3 -> 4 -> 5/Gate 2 -> 6`).

```powershell
# Windows
.venv\Scripts\python.exe -m corporate_engineer.cli run --ticket <TICKET> --task "<TASK>" --format markdown
```

```bash
# POSIX
.venv/bin/python -m corporate_engineer.cli run --ticket <TICKET> --task "<TASK>" --format markdown
```

Useful flags:
- `--interactive-gates`: approve Gates 1/2 (the `o-que-voce-faria` frontier advisor and the Staff Mentor run there). Without it the gates stay fail-closed.
- `--dry-run`: simulate every phase without mutating sources or pushing.
- `--strict-audit`: fail closed when the adversarial re-verification returns `HARDEN_REQUIRED`.
- `--create-pr`: at DELIVER, push the branch and open the GitHub PR automatically (requires an authenticated `gh` session).
- `--allow-web-auth`: when no `gh` session exists, allow the browser OAuth login (`gh auth login --web`). Existing keyring sessions are always reused first; browser cookies are never read.
- `--max-turns <N>`: bound the loop.

## 2.1 BDD/ATDD in the RED phase (IMP-0124)

For `MEDIUM`/`HIGH` tasks, after Gate 1 the RED phase (Phase 2) starts from the acceptance criteria agreed in Phase 1.2, expressed as Gherkin scenarios (`Given/When/Then`) in `tests/features/*.feature` executed via `pytest-bdd` (steps in `tests/step_defs/`, public behaviour only). `LOW` tasks stay on the fast-path without `.feature` files. A scenario without a step binding must fail closed.

## 3. Report Honestly
Report the fields from the `RunExecutionReport`: `status`, `final_phase`, `iterations`, `checkpoints_created`, `audit_passed`, `is_simulated` and `warnings`. Never claim `DELIVER` without the report. On failure, read the checkpoint (`cp_<ticket>_<phase>_<n>.json`) and feed the failure back into the next iteration.

> **PR link utility (explicit offline tool)**: on a `feat/`/`fix/` branch, `python .agents/orchestration/hooks/pr_link_generator.py` prints the pre-filled GitHub PR link and push status. It is not registered as a lifecycle hook on purpose (it pushes the branch); use it only at Gate 2.
