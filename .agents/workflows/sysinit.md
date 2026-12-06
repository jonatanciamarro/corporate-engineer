---
description: Universal Corp-Pipeline wake-up (/sysinit): verifies live Git/state.md, EnvironmentDoctor, ONNX NLI inference, MCP stdio handshake, fast quality gate, and multi-harness adapters.
---
# Universal `/sysinit` Wake-Up Protocol (`IMP-0057`)

Execute this deterministic wake-up sequence whenever starting a session, resuming after a server restart, or switching harnesses (Antigravity, OpenCode, Claude Code, Codex, Gemini CLI).

## 1. Read Living State
1. Read `state.md` at the repository root to recover active context, test health, and pending backlog items.

## 2. Run Real Wake-Up Probes (No Theater)
Run the real CLI probe (auto-remediating `SAFE_LOCAL` gaps per `Resolution-First`) or call the read-only MCP tool `sysinit_probe`:

```powershell
# Windows (.venv)
.venv\Scripts\python.exe -m corporate_engineer.cli sysinit --format markdown
```

```bash
# POSIX (.venv)
.venv/bin/python -m corporate_engineer.cli sysinit --format markdown
```

If `.venv` is missing or broken, fall back to `python -m corporate_engineer.cli sysinit --format markdown` (setting `PYTHONPATH=src` if needed).

## 3. Check for Stale Harness MCP Cache
Compare the `mcp_tools_count` and `expected_mcp_tools_count` returned by `sysinit` against the MCP tools actually visible in your current harness session:
- If `sysinit_probe` is **not** present in the harness's live MCP tool list even though `mcp_stdio_handshake` reports it on disk, warn the user explicitly: **`MCP_CACHE_STALE`** — reload/restart the harness MCP server so newly added tools become visible.

## 4. Report Honest Readiness
Summarize the exact probe results (`READY` | `REMEDIATED` | `DEGRADED`) without inventing metrics:
- Active Git branch vs `state.md` (`state_md_synced` and dirty files count)
- `EnvironmentDoctor` status (`auto_fixed_count`, pending `SAFE_LOCAL` / `SYSTEM_MUTATION`)
- `System-One` live inference (`onnx_probe_engine` and any `onnx_probe_fallback`)
- MCP stdio handshake (`mcp_handshake_ok`, `mcp_tools_count` / `expected_mcp_tools_count`)
- Fast security & wiring gate (`secret_scan` + `audit --wiring`)
- Next actionable step from `state.md`
