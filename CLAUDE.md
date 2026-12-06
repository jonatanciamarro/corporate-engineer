# Claude Code Project Adapter (`CLAUDE.md`)

This repository's authoritative standards, registries, and Corp-Pipeline protocol live in `AGENTS.md` and `.agents/orchestration/`.

## Mandatory Session Wake-Up (`/sysinit`)

When starting a session in Claude Code or receiving `/sysinit`, follow `.claude/commands/sysinit.md` (which delegates to `.agents/workflows/sysinit.md`):

1. Read `state.md` and `AGENTS.md`.
2. Execute `.venv\Scripts\python.exe -m corporate_engineer.cli sysinit --format markdown` (or `.venv/bin/python -m corporate_engineer.cli sysinit --format markdown` on POSIX, or MCP tool `sysinit_probe`).
3. Verify `state_md_synced`, `EnvironmentDoctor`, live ONNX NLI inference, MCP stdio handshake parity, and `secret_scan` + `wiring`.

## Operating Rules
- Follow Shift-Left TDD (`tests/` RED -> `src/` GREEN), Pydantic v2 `_FrozenDTO`, 6-link Auto-Wiring (Invariante 9), and Pre-Flight (`pytest`, `ruff`, `mypy`, `secret_scanner.py`, `audit --wiring --strict`).
- Consult `.agents/orchestration/capability-registry.md` and `.agents/rules/corp-pipeline-orchestrator.md` before planning or editing code.
