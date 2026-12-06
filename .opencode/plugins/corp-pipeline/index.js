// Corp-Pipeline live wiring for OpenCode (V2 server-part plugin) — Invariante 9.
// Mirrors the lifecycle dispatch declared in .agents/hooks.json so framework
// modules fire automatically in the agent loop instead of remaining reachable
// only through the self-referential wiring audit. All hook failures are
// absorbed (CHAOS-001 contract): a broken hook must never break the loop.
import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";

const HOOK_TIMEOUT_MS = 15_000;
const WRITE_EDIT_TOOLS = /^(write|edit|patch|multiedit|write_file|edit_file)$/i;

function resolveWorkspacePython(root) {
  const candidates =
    process.platform === "win32"
      ? [path.join(root, ".venv", "Scripts", "python.exe")]
      : [path.join(root, ".venv", "bin", "python")];
  for (const candidate of candidates) {
    if (fs.existsSync(candidate)) return candidate;
  }
  return "python";
}

function dispatch(root, hookName, payload) {
  try {
    const hooksDir = path.join(root, ".agents", "orchestration", "hooks");
    const runner = path.join(hooksDir, "run_hook.py");
    const result = spawnSync(resolveWorkspacePython(root), [runner, hookName], {
      cwd: hooksDir,
      input: `${JSON.stringify(payload ?? {})}\n`,
      encoding: "utf8",
      timeout: HOOK_TIMEOUT_MS,
      windowsHide: true,
    });
    const output = `${result.stdout ?? ""}${result.stderr ?? ""}`.trim();
    if (output) {
      for (const line of output.split("\n")) {
        console.error(`[corp-pipeline:${hookName}] ${line}`);
      }
    }
    if (result.error) {
      console.error(`[corp-pipeline:${hookName}] spawn error: ${result.error.message}`);
    }
    try {
      return JSON.parse(result.stdout ?? "null");
    } catch {
      return null;
    }
  } catch (error) {
    console.error(`[corp-pipeline:${hookName}] absorbed: ${error?.message ?? error}`);
    return null;
  }
}

export default {
  id: "corp-pipeline",
  async setup(ctx) {
    const root = ctx?.location?.directory ?? process.cwd();

    // SessionStart — bootstrap context injection on plugin load.
    dispatch(root, "session_start", { source: "opencode-plugin" });

    // PreInvocation — proactive advisor on prompt admission (once per prompt).
    await ctx.session.hook("prompt", (event) => {
      dispatch(root, "proactive_advisor", { text: event?.prompt?.text ?? "" });
    });

    // PreToolUse — security guard before write/edit tools (mirrors hooks.json matcher).
    await ctx.tool.hook("execute.before", (event) => {
      const tool = String(event?.tool ?? "");
      if (!WRITE_EDIT_TOOLS.test(tool)) return;
      const verdict = dispatch(root, "pre_tool_security_guard", {
        tool,
        input: event?.input ?? {},
      });
      const blocked =
        verdict?.decision === "block" || verdict?.permissionDecision === "deny";
      if (blocked) {
        throw new Error(
          `[corp-pipeline] pre_tool_security_guard bloqueou ${tool}: ${verdict?.reason ?? "sem detalhes"}`,
        );
      }
    });

    // PostToolUse — auto healer after write/edit tools complete or fail.
    await ctx.tool.hook("execute.after", (event) => {
      const tool = String(event?.tool ?? "");
      if (!WRITE_EDIT_TOOLS.test(tool)) return;
      dispatch(root, "post_tool_auto_healer", { tool, status: event?.status ?? "" });
    });

    // Stop — session turnover gate when the turn goes idle.
    const controller = new AbortController();
    void (async () => {
      try {
        for await (const _event of ctx.event.subscribe({
          types: ["session.idle"],
          signal: controller.signal,
        })) {
          dispatch(root, "session_turnover_gate", { event: "session.idle" });
        }
      } catch (error) {
        console.error(
          `[corp-pipeline:session_turnover_gate] stream absorbed: ${error?.message ?? error}`,
        );
      }
    })();

    return () => controller.abort();
  },
};
