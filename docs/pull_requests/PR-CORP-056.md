# PR-CORP-056 -- feat(orchestrator,agents,skills,mcp,cli): IMP-0059 -- Skill `o-que-voce-faria`, Subagente `frontier-staff-advisor` & Integração Automática nos Gates 1 e 2 (ADR-049)

> **Branch**: `feat/IMP-0059-frontier-advisor-gates`
> **Base**: `main` (`533b589`, pós-merge `PR #58`)
> **ADR**: `docs/adr/ADR-049-o-que-voce-faria-skill-and-frontier-advisor-gate-integration.md`
> **Plano**: `docs/plans/PLAN-IMP-0059-frontier-advisor-and-gates.md`
> **Data**: `2026-12-06`
> **Pre-Flight**: `APPROVED (576/576 PASS em 547.32s | Ruff 0 | Mypy 0 | Secrets 0 | Wiring 59/59 + Reachability 46/46 PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0059` |
| Categoria | `ORCHESTRATION` / `CAPABILITY` / `GOVERNANCE` |
| Título | Skill `o-que-voce-faria` (Staff+ × PhD IA de Fronteira) & Subagente `frontier-staff-advisor` nos Gates 1 e 2 |
| ADR | `ADR-049` |
| Branch | `feat/IMP-0059-frontier-advisor-gates` |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Full suite (`pytest -q`) | PASS | `576 passed in 547.32s` (inclui 9 testes em `tests/test_frontier_advisor_and_gates.py` + 2 em `tests/test_advisor.py`) |
| Ruff check / format | PASS | `All checks passed!` / `247 files already formatted` |
| Mypy | PASS | `0 issues` (`138 source files`) |
| Secret Scanner | PASS | `0 secrets` |
| Wiring / Reachability | PASS | `wiring_audit` `59/59 PASS`; `runtime_reachability` `46` módulos (`25 LIVE_HOOK` + `13 LIVE_MCP` + `8 OFFLINE_TOOL`), zero órfãos/CLI-only |

## 3. Resumo das Mudanças

1. **Skill `DAILY` `.agents/skills/o-que-voce-faria/`**: `SKILL.md` (Fase 0 Desambiguação + Protocolo em 6 Etapas + Escada de Agência `0..4` + Rótulos Epistêmicos + Hard Blocks), `references/{decision-matrices,failure-taxonomy,eval-and-redteam,anti-patterns}.md` e `examples/worked-dilemmas.md`; curadoria sincronizada para `23 DAILY / 310 LIBRARY`.
2. **Subagente `.agents/agents/frontier-staff-advisor.md`**: persona consultiva para Gates 1 e 2 + registro em `agent-registry.md` + disparo automático obrigatório em `.agents/rules/corp-pipeline-orchestrator.md` e `.agents/skills/corp-pipeline/SKILL.md`.
3. **Contratos & Motor (`models.py`, `orchestrator/frontier_advisor.py`)**: `_FrozenDTO` (`GatePhase`, `HumanGateAction`, `GateAdvisoryReport`, `GateHumanDecision`), extensões retrocompatíveis em `AgentState`/`AnticipationPlan`, e `FrontierStaffAdvisorEngine` ancorado em AST + `BlastRadiusAnalyzer` + `AdversarialVerdict`.
4. **Automação nos 6 Elos**:
   - `AutonomousEngineeringGraph` (`orchestrator/graph.py`): `step_gate_1()` / `step_gate_2()` automáticos + `gate_handler` plugável (`CONFIRM`, `DENY` fail-closed, `REPROMPT` limitado por `max_reprompts=2`).
   - `ProactiveAnticipator` + `PreInvocation` (`anticipator.py`, `hooks_runner.py`): tag `ADV:D<degrau>/<acao>` dentro de `<= 300` chars.
   - `SwarmCoordinator` (`swarm.py`): papel determinístico `frontier-staff-advisor`.
   - `CorporateEngineerMCPServer` (`mcp/server.py`): tool read-only `frontier_advise` (`mutating=False`, confinamento de path).
   - CLI modular (`cli/commands/advisor.py`, `cli/parser.py`, `cli/main.py`): comando `gate-advise` e `--interactive-gates` no `run`; domínio `advisor` no `ContextAwarePromptRefiner`; exports `__all__`.
