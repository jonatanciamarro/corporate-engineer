import { spawnSync } from "node:child_process";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const pluginDir = path.dirname(fileURLToPath(import.meta.url));
const repoRoot = path.resolve(pluginDir, "..", "..", "..");
const pyLauncher = path.join(pluginDir, "launch_mcp.py");

function emitFallback(primary, fallback, reason, actionRequired) {
  const payload = {
    event: "fallback_triggered",
    component: "mcp_launcher_mjs",
    primary,
    fallback,
    reason,
    action_required: actionRequired,
    timestamp: new Date().toISOString(),
  };
  process.stderr.write(`${JSON.stringify(payload)}\n`);
}

function canRunPython(candidate) {
  const probe = spawnSync(candidate, ["--version"], {
    stdio: "ignore",
    windowsHide: true,
  });
  return !probe.error && probe.status === 0;
}

function resolvePythonExecutable() {
  const venvCandidates = [
    path.join(repoRoot, ".venv", "Scripts", "python.exe"),
    path.join(repoRoot, ".venv", "bin", "python"),
  ];
  for (const candidate of venvCandidates) {
    if (fs.existsSync(candidate)) {
      return candidate;
    }
  }

  const systemCandidates =
    process.platform === "win32" ? ["py", "python3", "python"] : ["python3", "python"];
  let chosen = systemCandidates[systemCandidates.length - 1];
  for (const candidate of systemCandidates) {
    if (canRunPython(candidate)) {
      chosen = candidate;
      break;
    }
  }

  emitFallback(
    ".venv python",
    chosen,
    "Repository .venv python not found; falling back to system Python",
    "Create .venv in repository root and install project dependencies",
  );
  return chosen;
}

const targetPython = resolvePythonExecutable();
const child = spawnSync(targetPython, [pyLauncher, ...process.argv.slice(2)], {
  cwd: pluginDir,
  stdio: "inherit",
  windowsHide: true,
});

if (child.error) {
  emitFallback(
    targetPython,
    "none",
    `Failed to launch MCP server: ${child.error.message}`,
    "Verify Node.js and Python interpreter availability",
  );
  process.exit(1);
}

process.exit(child.status ?? 1);
