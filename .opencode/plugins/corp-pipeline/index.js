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
// PreToolUse guard also covers shell tools: destructive commands and secrets
// piped through bash must be blocked before execution (IMP-0058).
const GUARDED_TOOLS = /^(write|edit|patch|multiedit|write_file|edit_file|bash|run_command|shell)$/i;

// OpenCode tool names/args -> Corp-Pipeline hook contract (toolCall.name/args).
// Without this translation the security guard and the auto-healer receive an
// empty payload and silently no-op (IMP-0058).
const HOOK_TOOL_NAMES = {
  write: "write_file",
  edit: "edit_file",
  multiedit: "edit_file",
  patch: "edit_file",
  write_file: "write_file",
  edit_file: "edit_file",
};

export function toHookPayload(tool, input) {
  const name = HOOK_TOOL_NAMES[String(tool).toLowerCase()] ?? String(tool);
  const raw = input && typeof input === "object" ? input : {};
  const edits = Array.isArray(raw.edits) ? raw.edits : [];
  const editText = edits
    .map((edit) => edit?.newString ?? edit?.new_string ?? edit?.content ?? "")
    .filter(Boolean)
    .join("\n");
  const content = raw.content ?? raw.newString ?? raw.new_string ?? editText;
  return {
    toolCall: {
      name,
      args: {
        Path: raw.filePath ?? raw.path ?? raw.file_path ?? "",
        Content: content,
        Replacement: raw.newString ?? raw.new_string ?? content,
        CommandLine: raw.command ?? "",
      },
    },
  };
}

// Corp-Pipeline hooks answer with protojson injectSteps[].systemMessage.systemMessage.
// OpenCode has no such channel, so the text must be folded into the prompt draft.
export function extractInjectedMessages(result) {
  if (!result || typeof result !== "object") return "";
  const steps = Array.isArray(result.injectSteps) ? result.injectSteps : [];
  const messages = [];
  for (const step of steps) {
    const message = step?.systemMessage?.systemMessage;
    if (typeof message === "string" && message.trim()) messages.push(message.trim());
  }
  return messages.join("\n");
}

// Stop verdicts cannot block `session.idle` in OpenCode, so they are folded into
// the next prompt draft instead of being discarded (turnover warnings stay real).
export function stopVerdictMessage(verdict) {
  if (!verdict || typeof verdict !== "object") return "";
  const parts = [];
  if (typeof verdict.reason === "string" && verdict.reason.trim()) {
    parts.push(verdict.reason.trim());
  }
  const injected = extractInjectedMessages(verdict);
  if (injected) parts.push(injected);
  return parts.join("\n");
}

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

    // SessionStart — bootstrap context, injected into the first prompt draft.
    let bootstrapContext = extractInjectedMessages(
      dispatch(root, "session_start", { source: "opencode-plugin" }),
    );
    // Stop verdicts are delivered on the next prompt (no idle-block channel here).
    let pendingStopContext = "";

    // PreInvocation — proactive advisor on prompt admission (once per prompt).
    await ctx.session.hook("prompt", (event) => {
      const promptText = event?.prompt?.text ?? "";
      const advice = extractInjectedMessages(
        dispatch(root, "proactive_advisor", {
          text: promptText,
          lastUserInput: promptText,
        }),
      );
      const injected = [bootstrapContext, pendingStopContext, advice]
        .filter(Boolean)
        .join("\n\n");
      bootstrapContext = "";
      pendingStopContext = "";
      if (injected && typeof event?.prompt?.text === "string") {
        event.prompt.text = `${event.prompt.text}\n\n${injected}`;
      }
    });

    // PreToolUse — security guard before write/edit/shell tools (mirrors hooks.json matcher).
    await ctx.tool.hook("execute.before", (event) => {
      const tool = String(event?.tool ?? "");
      if (!GUARDED_TOOLS.test(tool)) return;
      const verdict = dispatch(
        root,
        "pre_tool_security_guard",
        toHookPayload(tool, event?.input),
      );
      if (verdict === null && process.env.CORP_HOOK_FAIL_OPEN !== "1") {
        throw new Error(
          `[corp-pipeline] pre_tool_security_guard indisponivel (timeout/erro) para ${tool}: fail-closed. Defina CORP_HOOK_FAIL_OPEN=1 para o comportamento legado.`,
        );
      }
      const blocked =
        verdict?.decision === "block" ||
        verdict?.decision === "deny" ||
        verdict?.permissionDecision === "deny";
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
      dispatch(root, "post_tool_auto_healer", {
        ...toHookPayload(tool, event?.input),
        status: event?.status ?? "",
      });
    });

    // Stop — session turnover gate when the turn goes idle.
    const controller = new AbortController();
    void (async () => {
      try {
        for await (const _event of ctx.event.subscribe({
          types: ["session.idle"],
          signal: controller.signal,
        })) {
          const verdict = dispatch(root, "session_turnover_gate", { event: "session.idle" });
          pendingStopContext = stopVerdictMessage(verdict);
        }
      } catch (error) {
        console.error(
          `[corp-pipeline:session_turnover_gate] stream absorbed: ${error?.message ?? error}`,
        );
      }
    })();

    // PostCompact — re-bootstrap the Corp-Pipeline context after compaction:
    // the summary may have dropped state.md-derived context, so session_start
    // runs again and its output is delivered on the next prompt.
    const compactController = new AbortController();
    void (async () => {
      try {
        for await (const _event of ctx.event.subscribe({
          types: ["session.compaction.ended"],
          signal: compactController.signal,
        })) {
          const context = extractInjectedMessages(
            dispatch(root, "session_start", { source: "post-compact" }),
          );
          if (context) {
            pendingStopContext = [pendingStopContext, context].filter(Boolean).join("\n");
          }
        }
      } catch (error) {
        console.error(
          `[corp-pipeline:session_start] post-compact stream absorbed: ${error?.message ?? error}`,
        );
      }
    })();

    return () => {
      controller.abort();
      compactController.abort();
    };
  },
};
