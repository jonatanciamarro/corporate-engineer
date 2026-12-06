# ADR-050: Comando Universal `/sysinit` & Wake-Up Real Multi-Harness (`IMP-0057`)

- **Status**: Accepted / Implemented (`IMP-0057`, Gate 1 aprovado em 2026-12-06)
- **Data**: 2026-12-06
- **Ticket / Melhoria**: `IMP-0057`
- **Autores**: Corp-Pipeline Master Orchestrator

---

## 1. Contexto & Problema

O `corporate-engineer` possui hoje um ecossistema robusto de qualidade, AST, ONNX NLI, MCP e governança, mas a inicialização ("acordar" o sistema ao iniciar uma sessão) sofre de três fragilidades estruturais observadas em produção:

1. **Dependência passiva de hooks específicos de cada harness**: `.agents/hooks.json` atende apenas o runtime Antigravity e `.opencode/plugins/corp-pipeline/index.js` atende apenas o OpenCode. Harnesses como Claude Code, Codex ou sessões retomadas após `server restart` ficam sem disparo inicial automático.
2. **Ausência de verificação real no wake-up atual**: `.agents/orchestration/hooks/session_start.py` apenas extrai texto estático da tabela Markdown de `state.md`, sem sondar se `.venv`, `onnxruntime`, artefatos ONNX, servidor MCP e repositório Git estão operacionais no runtime corrente.
3. **Proibição ampla em `workflow-registry.md`**: a regra #3 de `.agents/orchestration/workflow-registry.md` bloqueava qualquer referência a `.claude/`, impedindo ponteiros finos multi-harness mesmo quando o usuário opera explicitamente entre Antigravity, OpenCode, Claude Code e Codex.

## 2. Requisitos Alinhados (`grill-me_v2`)

1. **Escopo Multi-Harness (Nível 1)**:
   - Núcleo único e canônico: `.agents/workflows/sysinit.md` + motor Python `UniversalSysInitEngine` (`src/corporate_engineer/orchestrator/sysinit.py`) + CLI `corporate-engineer sysinit` + tool MCP read-only `sysinit_probe`.
   - Adaptadores finos multi-harness apontando para o mesmo núcleo: `.opencode/commands/sysinit.md`, `.claude/commands/sysinit.md`, `CLAUDE.md`, `AGENTS.md` (Codex/OpenCode/Antigravity) e `GEMINI.md` (Antigravity/Gemini CLI).
   - Atualizar `.agents/orchestration/workflow-registry.md` §4 regra #3 para diferenciar **scripts fantasmas legados** (proibidos: `scripts/hooks/quality-gate.js`, `ecc-agentshield`) de **adaptadores finos multi-harness versionados** (permitidos: `.claude/commands/sysinit.md`, `CLAUDE.md`).
2. **Arquitetura de Sondas Reais & Latência (Nível 2 & 3)**:
   - Execução paralela via `ThreadPoolExecutor` com `contextvars.copy_context()` e `threading.RLock()`, preservando latência reduzida (`~5–7s` local com todas as 6 sondas incluindo handshake MCP frio) sem executar `pytest` durante o wake-up, e flags CLI `--skip-mcp-probe` / `--timeout` / `--strict` para ajuste explícito do operador.
   - 6 sondas determinísticas reais com evidência observável:
     1. `state_and_git`: reconciliação direta entre `state.md` e estado vivo do Git (`git rev-parse --abbrev-ref HEAD` + `git status --porcelain` + `origin/main` local, tratando `dubious ownership`/detached `HEAD` explicitamente sem fallback silencioso para `"main"`).
     2. `environment_doctor`: diagnóstico real via `EnvironmentDoctor` (`fix=True` padrão na CLI para remediação `SAFE_LOCAL` pela política *Resolution-First*; estritamente `fix=False` no MCP `sysinit_probe` por menor privilégio).
     3. `onnx_nli_probe`: micro-inferência real via `SystemOneRouter.assess_risk(...)` sob `capture_fallback_events()`, distinguindo inferência ONNX NLI real de degradação `heuristic-fallback`.
     4. `mcp_stdio_handshake`: handshake JSON-RPC 2.0 real (`initialize` + `tools/list`) com timeout estrito (`8.0s` padrão tolerando cold-start Windows, configurável via `--timeout`) via `node .agents/plugins/corporate-engineer/launch_mcp.mjs` (com `--workspace <root>` ou `cwd=plugin_dir`, fallback testável para `sys.executable -m corporate_engineer.cli mcp serve`), encerrando **toda a árvore de processos** em `finally` (`CREATE_NEW_PROCESS_GROUP` + `taskkill /T /F /PID` no Windows) e comparando com `expected_mcp_tools_count` para detectar cache stale no harness.
     5. `fast_quality_gate`: execução de `QualityGateRunner.run_secret_scan()` + `run_wiring_audit(strict_reachability=False)` sem `pytest` (medindo e expondo `duration_ms` real).
     6. `harness_adapters`: auditoria da presença e consistência dos pontos de entrada multi-harness no workspace.
3. **Segurança & Imutabilidade (Nível 4)**:
   - Contratos Pydantic v2 `_FrozenDTO` (`frozen=True`) em `src/corporate_engineer/models.py`.
   - `sysinit_probe` no `CorporateEngineerMCPServer` com `mutating=False` (`allow_mutations=False` preservado), zero mutação em disco pelo MCP e confinamento estrito do `workspace_root`.
   - Subprocessos Git e MCP sempre com `shell=False`, timeout explícito e encerramento garantido em `finally` (`kill`/`wait` em timeout).
   - Concorrência protegida por `threading.RLock()` e telemetria via `AgentTracer` (`ContextVar`).

## 3. Decisão Arquitetural

Implementar o motor `UniversalSysInitEngine` em `src/corporate_engineer/orchestrator/sysinit.py` conectado aos 6 elos obrigatórios (Invariante 9 / `ADR-044`):
- **Elo 1 (DTOs)**: `SysInitProbeStatus`, `SysInitCheckResult`, `SysInitReport` em `src/corporate_engineer/models.py`.
- **Elo 2 (Exports)**: exportar `UniversalSysInitEngine` em `src/corporate_engineer/orchestrator/__init__.py` e `src/corporate_engineer/__init__.py`.
- **Elo 3 (CLI Modular)**: registrar `sysinit` em `src/corporate_engineer/cli/commands/sysinit.py`, `cli/commands/__init__.py`, `cli/parser.py` e `cli/main.py` (`--no-fix`, `--no-cache`, `--skip-mcp-probe`, `--timeout`, `--format [text|json|markdown]`, `--output`).
- **Elo 4 (Prompt Refiner)**: mapear domínio `"sysinit"` (`sysinit`, `wake-up`, `wakeup`, `acordar`, `harness`) em `ContextAwarePromptRefiner.DOMAIN_KEYWORDS`.
- **Elo 5 (Disparo Vivo — MCP + Workflows/Adapters)**: registrar tool read-only `sysinit_probe` no `CorporateEngineerMCPServer` (`LIVE_MCP`, mantendo zero módulos `CLI_ONLY` ou órfãos no `RuntimeReachabilityAudit`) + workflow `.agents/workflows/sysinit.md` + adaptadores `.opencode/commands/sysinit.md`, `.claude/commands/sysinit.md`, `CLAUDE.md`, `AGENTS.md`, `GEMINI.md` e registros em `.agents/orchestration/`.
- **Elo 6 (Shift-Left TDD + Chaos Matrix)**: suíte `tests/test_sysinit.py` cobrindo probes reais, modo read-only MCP vs `--fix` CLI, isolamento de `RuntimeReachabilityAudit`, concorrência com `RLock` (`VULN-001` / `CHAOS-001`) e timeout/cleanup de handshake MCP travado (`CHAOS-002`).

## 4. Alternativas Consideradas

| Opção | Motivo da Rejeição |
|---|---|
| Apenas arquivo markdown `.agents/workflows/sysinit.md` | Viraria instrução textual sem garantia de execução real nem alcançabilidade verificável (`RuntimeReachabilityAudit`); não detectaria crash de MCP ou fallback silencioso de ONNX de forma determinística. |
| Incluir `pytest` smoke suite (~2 min) em todo `/sysinit` | Violaria o SLA `< 5s` de abertura de sessão e desencorajaria o uso contínuo em todo chat novo. |
| Permitir que `sysinit_probe` no MCP aplique `--fix` automaticamente | Quebraria o princípio de menor privilégio (`allow_mutations=False` por padrão no `CorporateEngineerMCPServer`). |

## 5. Consequências, Blast Radius & Rollback

- **Blast Radius**: `models.py`, `orchestrator/{sysinit,__init__}.py`, `__init__.py`, `mcp/server.py`, `cli/{parser,main,commands/{__init__,sysinit}}.py`, `prompt/refiner.py`, `.agents/{workflows,orchestration}/`, `.opencode/commands/`, `.claude/commands/`, `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `tests/test_sysinit.py`.
- **Rollback**: reverter a branch `feat/IMP-0057-universal-sysinit` antes do merge ou `git revert` único; os novos DTOs e a tool MCP são puramente aditivos e não alteram assinaturas de comandos ou tools existentes.
