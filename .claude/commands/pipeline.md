---
description: Run the full Corp-Pipeline graph (all phases, Gates 1/2 with the frontier advisor and Staff Mentor, TDD, Pre-Flight, delivery) for a task.
---

Follow `.agents/workflows/pipeline.md` for the task: `$ARGUMENTS`

In short:

1. Read `state.md` and `AGENTS.md`.
2. Run the real graph (`AutonomousEngineeringGraph`):
   - Windows: `.venv\Scripts\python.exe -m corporate_engineer.cli run --ticket <TICKET> --task "$ARGUMENTS" --format markdown`
   - Linux/macOS: `.venv/bin/python -m corporate_engineer.cli run --ticket <TICKET> --task "$ARGUMENTS" --format markdown`
3. Use `--interactive-gates` when the user wants to approve Gates 1/2; `--dry-run` to simulate; `--strict-audit` to block on `HARDEN_REQUIRED`; `--create-pr` to open the PR at DELIVER and `--allow-web-auth` to permit browser login when no `gh` session exists.
4. Report `status`, `final_phase`, checkpoints and `audit_passed` from the report. Never claim `DELIVER` without it.
