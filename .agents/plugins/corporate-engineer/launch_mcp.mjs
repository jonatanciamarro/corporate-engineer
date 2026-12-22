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

// Minimal single/multi '*' glob (no dependency): resolves install locations like
// .../uv/python/*/python.exe without assuming a specific runtime version.
function globPattern(pattern) {
  const star = pattern.indexOf("*");
  if (star === -1) {
    return fs.existsSync(pattern) ? [pattern] : [];
  }
  const slash = Math.max(pattern.lastIndexOf("/", star), pattern.lastIndexOf("\\", star));
  if (slash === -1) {
    return [];
  }
  const baseDir = pattern.slice(0, slash);
  const rest = pattern.slice(slash + 1).split(/[\\/]/);
  const head = rest[0];
  const tail = rest.slice(1).join(path.sep);
  let entries = [];
  try {
    entries = fs.readdirSync(baseDir);
  } catch {
    return [];
  }
  const matches = [];
  for (const entry of entries) {
    if (head.includes("*") ? !new RegExp(`^${head.replace(/\*/g, ".*")}$`).test(entry) : entry !== head) {
      continue;
    }
    const next = tail ? path.join(baseDir, entry, tail) : path.join(baseDir, entry);
    matches.push(...globPattern(next));
  }
  return matches;
}

// IMP-0100: interpreter locations already known to the Python doctor, so a
// degraded PATH (no python) does not take the MCP server down.
function knownPythonCandidates() {
  const home = process.env.USERPROFILE || process.env.HOME || "";
  const local = process.env.LOCALAPPDATA || "";
  const appData = process.env.APPDATA || "";
  const patterns =
    process.platform === "win32"
      ? [
          path.join(appData, "uv", "python", "*", "python.exe"),
          path.join(local, "uv", "python", "*", "python.exe"),
          path.join(local, "Programs", "Python", "Python3*", "python.exe"),
          path.join(home, ".local", "bin", "python.exe"),
        ]
      : [
          path.join(home, ".local", "share", "uv", "python", "*", "bin", "python3"),
          path.join(home, ".local", "bin", "python3"),
          "/usr/local/bin/python3",
          "/usr/bin/python3",
        ];
  return patterns.flatMap(globPattern);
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
  const override = process.env.CORP_PYTHON_BIN;
  const ordered = [
    ...(override ? [override] : []),
    ...systemCandidates,
    ...knownPythonCandidates(),
  ];
  let chosen = ordered[ordered.length - 1] || "python";
  for (const candidate of ordered) {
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
