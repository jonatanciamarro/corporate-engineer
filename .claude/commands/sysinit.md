---
description: Wake up Corp-Pipeline in Claude Code via real sysinit probes (state.md, EnvironmentDoctor, ONNX NLI, MCP handshake, secret/wiring gate).
---

Follow `.agents/workflows/sysinit.md`:

1. Read `state.md` and `AGENTS.md` at the repository root.
2. Run the live wake-up probe (`SAFE_LOCAL` auto-remediation enabled on CLI, or read-only via MCP `sysinit_probe`):
   - Windows: `.venv\Scripts\python.exe -m corporate_engineer.cli sysinit --format markdown`
   - Linux/macOS: `.venv/bin/python -m corporate_engineer.cli sysinit --format markdown`
3. Check `mcp_tools_count` vs `expected_mcp_tools_count` and warn explicitly (`MCP_CACHE_STALE`) if the harness session does not yet expose `sysinit_probe`.
4. Report the honest readiness status (`READY` | `REMEDIATED` | `DEGRADED`), active branch, any fallbacks, and immediate next steps from `state.md`.
