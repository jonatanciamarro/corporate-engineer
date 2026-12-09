"""Shift-Left TDD: disparo vivo dos modulos no harness OpenCode (Invariante 9).

Garante que `.agents/hooks.json` (registro interno) tenha um consumidor real no
harness em uso (OpenCode): `opencode.json` conectando o servidor MCP e um plugin
server-part em `.opencode/plugins/corp-pipeline/` despachando os 5 hooks de
ciclo de vida. Sem este wiring, os modulos ficam "vivos" apenas na auditoria
auto-referente (hooks.json como raiz) e nada dispara no loop do agente.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

WORKSPACE_ROOT = Path(__file__).resolve().parent.parent
OPENCODE_CONFIG_PATH = WORKSPACE_ROOT / "opencode.json"
PLUGIN_FILE_PATH = WORKSPACE_ROOT / ".opencode" / "plugins" / "corp-pipeline" / "index.js"
HOOKS_JSON_PATH = WORKSPACE_ROOT / ".agents" / "hooks.json"

EXPECTED_LIFECYCLE_HOOKS = frozenset(
    {
        "session_start",
        "proactive_advisor",
        "pre_tool_security_guard",
        "post_tool_auto_healer",
        "session_turnover_gate",
    }
)


def _load_json(path: Path) -> dict[str, Any]:
    raw = path.read_text(encoding="utf-8")
    data = json.loads(raw)
    assert isinstance(data, dict)
    return data


def _plugin_source() -> str:
    assert PLUGIN_FILE_PATH.is_file(), (
        f"Plugin OpenCode ausente: {PLUGIN_FILE_PATH} — hooks de .agents/hooks.json "
        "nao sao consumidos por nenhum harness (zero disparo vivo)."
    )
    return PLUGIN_FILE_PATH.read_text(encoding="utf-8")


def test_opencode_config_wires_corporate_engineer_mcp_server() -> None:
    """opencode.json deve conectar o CorporateEngineerMCPServer (tools MCP vivas)."""
    assert OPENCODE_CONFIG_PATH.is_file(), (
        "opencode.json ausente: nenhuma tool MCP do framework fica alcancavel no loop do agente."
    )
    config = _load_json(OPENCODE_CONFIG_PATH)
    mcp_section = config.get("mcp")
    assert isinstance(mcp_section, dict), "Seção 'mcp' ausente no opencode.json"
    servers = mcp_section.get("servers")
    assert isinstance(servers, dict), "mcp.servers ausente no opencode.json (schema V2)"

    server = servers.get("corporate-engineer")
    assert isinstance(server, dict), "Servidor MCP 'corporate-engineer' nao configurado"
    assert server.get("type") == "local", "Servidor deve ser stdio local"
    assert server.get("disabled") is not True, "Servidor MCP nao pode nascer desabilitado"

    command = server.get("command")
    assert isinstance(command, list) and len(command) >= 2, "command do MCP invalido"
    # O launcher e um .mjs: precisa de um Node. Aceita `node` resolvido pelo PATH
    # ou um executavel Node absoluto (harness que sanitiza o PATH do servidor MCP).
    node_cmd = str(command[0])
    node_path = Path(node_cmd)
    assert node_cmd == "node" or node_path.name.lower() in {
        "node",
        "node.exe",
    }, f"Wrapper cross-platform launch_mcp.mjs exige node (recebido: {node_cmd!r})"
    if node_path.is_absolute():
        assert node_path.is_file(), f"Executavel Node absoluto nao existe: {node_path}"
    launcher = WORKSPACE_ROOT / str(command[1])
    assert launcher.is_file(), f"launch_mcp.mjs nao encontrado em {launcher}"
    assert "corporate_engineer.cli" in command, "Modulo MCP do framework ausente no comando"
    assert "mcp" in command and "serve" in command, "Subcomando 'mcp serve' ausente"


def test_opencode_plugin_dispatches_all_lifecycle_hooks() -> None:
    """Todo hook registrado em .agents/hooks.json deve ser despachado pelo plugin."""
    source = _plugin_source()
    for hook_name in sorted(EXPECTED_LIFECYCLE_HOOKS):
        assert hook_name in source, f"Hook '{hook_name}' nao despachado pelo plugin OpenCode"


def test_opencode_plugin_registers_v2_hook_domains() -> None:
    """Plugin deve usar os dominios V2: tool.execute.*, prompt admission e session.idle."""
    source = _plugin_source()
    assert 'hook("execute.before"' in source, "PreToolUse (security guard) nao registrado"
    assert 'hook("execute.after"' in source, "PostToolUse (auto healer) nao registrado"
    assert 'hook("prompt"' in source, "PreInvocation (proactive advisor) nao registrado"
    assert "session.idle" in source, "Stop (turnover gate) nao registrado via session.idle"
    assert "Plugin.define" in source or "setup(" in source, "Formato server-part V2 ausente"


def test_hooks_json_and_opencode_plugin_remain_in_parity() -> None:
    """Paridade mecanica: hook novo em hooks.json exige espelhamento no plugin OpenCode."""
    assert HOOKS_JSON_PATH.is_file(), ".agents/hooks.json desapareceu"
    hooks_config = _load_json(HOOKS_JSON_PATH)
    orchestrator = hooks_config.get("corp-pipeline-orchestrator")
    assert isinstance(orchestrator, dict)

    dispatched: set[str] = set()

    def _collect(node: object) -> None:
        if isinstance(node, dict):
            command = node.get("command")
            if isinstance(command, str):
                dispatched.update(re.findall(r"run_hook\.py\s+([a-zA-Z0-9_]+)", command))
            nested = node.get("hooks")
            if isinstance(nested, list):
                for child in nested:
                    _collect(child)
        elif isinstance(node, list):
            for child in node:
                _collect(child)

    for raw_commands in orchestrator.values():
        _collect(raw_commands)

    assert dispatched == set(EXPECTED_LIFECYCLE_HOOKS), (
        f"hooks.json divergiu do esperado: {sorted(dispatched)}"
    )

    source = _plugin_source()
    for hook_name in dispatched:
        assert hook_name in source, (
            f"Hook '{hook_name}' existe em hooks.json mas nao no plugin OpenCode (prateleira)."
        )


def test_opencode_plugin_normalizes_multiedit_edits() -> None:
    """MultiEdit edits[] must be flattened before reaching the Python guard."""
    source = _plugin_source()
    assert "raw.edits" in source, "Plugin OpenCode nao le edits[] de MultiEdit."
    assert "editText" in source, "Plugin OpenCode nao concatena o texto de edits[]."


def test_opencode_plugin_consumes_hook_output_instead_of_discarding_it() -> None:
    """O retorno dos hooks deve chegar ao loop: injeção no prompt e verdict no guard.

    Regressao do IMP-0058: o plugin executava os hooks e descartava a saida, entao
    o advisor nunca falava com o modelo e o guard/healer recebiam payload vazio.
    """
    source = _plugin_source()

    # PreInvocation: a mensagem injetada precisa entrar no rascunho do prompt.
    assert "extractInjectedMessages" in source, (
        "Plugin nao interpreta o protojson injectSteps dos hooks (saida descartada)."
    )
    assert "event.prompt.text" in source, (
        "Plugin nao injeta o contexto do hook no prompt do modelo (event.prompt.text)."
    )

    # Pre/PostToolUse: os hooks Python leem toolCall.name/args, nao tool/input.
    assert "toHookPayload" in source, (
        "Plugin nao traduz o evento OpenCode para o contrato toolCall do Corp-Pipeline."
    )
    assert "toolCall" in source, (
        "Payload enviado aos hooks de tool nao segue o contrato toolCall.name/args."
    )
    assert 'verdict?.decision === "deny"' in source, (
        "Veredito 'deny' do security guard nao bloqueia a execucao da tool."
    )


def test_hooks_json_and_plugin_guard_shell_commands() -> None:
    """Shell tools must reach the PreToolUse guard (destructive command protection)."""
    config = _load_json(HOOKS_JSON_PATH)
    orchestrator = config["corp-pipeline-orchestrator"]
    pre_tool_use = orchestrator["PreToolUse"]
    matchers = " ".join(str(entry.get("matcher", "")) for entry in pre_tool_use)
    assert "bash" in matchers or "run_command" in matchers, (
        f"PreToolUse nao cobre execucao de shell no Antigravity: {matchers!r}"
    )

    source = _plugin_source()
    assert "bash" in source and "run_command" in source, (
        "Plugin OpenCode nao envia tools de shell ao security guard."
    )


def test_opencode_plugin_fails_closed_when_guard_dispatch_returns_null() -> None:
    """A dead/timed-out guard must deny in OpenCode unless the escape hatch is set."""
    source = _plugin_source()
    assert "verdict === null" in source, "Plugin nao detecta dispatch nulo (fail-open silencioso)."
    assert "CORP_HOOK_FAIL_OPEN" in source, "Plugin nao respeita o escape hatch documentado."


def test_opencode_plugin_delivers_stop_verdict_to_next_prompt() -> None:
    """Stop verdicts must reach the model on the next prompt instead of being discarded."""
    source = _plugin_source()
    assert "stopVerdictMessage" in source, "Plugin descarta o veredito do Stop."
    assert "pendingStopContext = stopVerdictMessage(verdict)" in source, (
        "Veredito do session.idle nao e retido para entrega."
    )
    assert "bootstrapContext, pendingStopContext, advice" in source, (
        "Aviso do Stop nao e injetado no proximo prompt."
    )
