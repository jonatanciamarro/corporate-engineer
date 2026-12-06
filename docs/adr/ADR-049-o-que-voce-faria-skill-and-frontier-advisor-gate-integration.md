# ADR-049: Skill `o-que-voce-faria`, Subagente `frontier-staff-advisor` & Automação nos Gates 1 e 2 do Pipeline Principal

- **Status**: Accepted / Implemented (`IMP-0059`, Gates 1 e 2 aprovados pelo usuário em 2026-12-06)
- **Data**: 2026-12-06
- **Ticket / Melhoria**: `IMP-0059` (próximo ID livre após `IMP-0057`/`IMP-0058` no backlog)
- **Plano**: [PLAN-IMP-0059](docs/plans/PLAN-IMP-0059-frontier-advisor-and-gates.md)
- **Autores**: Corp-Pipeline Master Orchestrator

---

## 1. Contexto & Problema

O pipeline principal (`corp-pipeline` no protocolo `.agents/` e `AutonomousEngineeringGraph` em `src/corporate_engineer/orchestrator/graph.py`) já possui Loop Dialético (`1.5 -> 1.6 -> 1.7`) e mentoria adaptativa (`StaffMentorEngine` / `staff-mentor`), mas:

1. **Skill ausente**: a skill `o-que-voce-faria` (decisão arquitetural Staff+ × PhD em IA de fronteira com Escada de Agência `0..4`, Pareto, critérios de falsificação e eval-first) ainda não está instalada no catálogo `DAILY`.
2. **Subagente inexistente**: não existe persona dedicada nem motor determinístico que responda formalmente aos **Gates 1 e 2** com parecer estruturado para que o humano apenas **confirme, negue ou envie outro prompt**.
3. **Gates sem handler humano formal no grafo**: `AutonomousEngineeringGraph.run_pipeline()` salta de `REVERIFY` para `TDD` sem emitir parecer de Gate 1, e em `DELIVER` apenas zera `needs_human_approval` quando `auto_deliver=True`, sem protocolo de confirmação, negação fail-closed ou redirecionamento por novo prompt (`REPROMPT`).

## 2. Requisitos Não-Funcionais

- **Retrocompatibilidade**: todos os campos novos em `AgentState`, `AnticipationPlan` e `RunExecutionReport` devem usar defaults seguros em `_FrozenDTO` (`ConfigDict(frozen=True)`); chamadas existentes `run_pipeline(dry_run=...)` sem `gate_handler` preservam comportamento atual enquanto passam a registrar `gate_1_advisory` e `gate_2_advisory`.
- **Fail-Closed nos Gates**: exceção em `gate_handler`, resposta inválida ou ação `DENY` deve interromper imediatamente antes de mutação ou `git push` (`GATE_1_DENIED` / `GATE_2_DENIED`), mantendo `needs_human_approval=True`.
- **Anti-Loop Infinito**: `REPROMPT` limitado por `max_reprompts` (padrão `2`), emitindo status terminal seguro ao atingir o teto.
- **6 Elos & Alcance Vivo (ADR-044)**: módulo novo conectado em `_FrozenDTO`, `__all__`, CLI (`gate-advise`), `ContextAwarePromptRefiner`, `CapabilityWiringAuditor` / `RuntimeReachabilityAudit`, `PreInvocation` (`hooks_runner.py`), `SwarmCoordinator`, `AutonomousEngineeringGraph` e tool MCP read-only `frontier_advise`.
- **Zero Drift de Curadoria (ADR-035)**: sincronizar `CURATED_DAILY_SKILLS` (`22 -> 23`), `.agents/ecc-install-state.json`, `.agents/orchestration/skills-registry.md` e `.agents/orchestration/agent-registry.md`.

## 3. Decisão Arquitetural

1. **Instalar Skill `DAILY`**: `.agents/skills/o-que-voce-faria/` (`SKILL.md`, `references/{decision-matrices,failure-taxonomy,eval-and-redteam,anti-patterns}.md`, `examples/worked-dilemmas.md`).
2. **Criar Subagente/Persona**: `.agents/agents/frontier-staff-advisor.md` + registro em `agent-registry.md` e `ecc-install-state.json`.
3. **Criar Motor `FrontierStaffAdvisorEngine` (`src/corporate_engineer/orchestrator/frontier_advisor.py`)**:
   - Gera `GateAdvisoryReport(_FrozenDTO)` ancorado em AST (`CachedASTCodebaseIndexer`), `BlastRadiusAnalyzer`, `AdversarialVerdict` e evidências de auditoria (`QualityGateRunner` / `SemanticCodeEvaluator` no Gate 2).
   - Emite recomendação explícita (`CONFIRM` / `DENY` / `REPROMPT`), degrau da Escada de Agência (`0..4`), trade-off de Pareto, gatilhos de falsificação e opções prontas para o humano.
4. **Integrar ao Pipeline Principal**:
   - `AutonomousEngineeringGraph`: novos métodos `step_gate_1()` e `step_gate_2()` + suporte a `gate_handler` em `run_pipeline()` com telemetria OTel e checkpoints.
   - `ProactiveAnticipator` + `hooks_runner.py`: sumário compacto automático no turno 1 (`ADV:D<n>/<acao>`).
   - `SwarmCoordinator`: papel determinístico `"frontier-staff-advisor"` em `_DETERMINISTIC_ANALYZER_ROLES`.
   - `CorporateEngineerMCPServer`: tool read-only `frontier_advise` (`mutating=False`) com confinamento estrito de caminho.
   - `.agents/rules/corp-pipeline-orchestrator.md` e `.agents/skills/corp-pipeline/SKILL.md`: obrigatoriedade de execução automática do `frontier-staff-advisor` nos Gates 1 e 2 antes da confirmação humana.

## 4. Alternativas Consideradas

| Opção | Motivo da Rejeição |
|---|---|
| Apenas arquivo `.md` em `.agents/` sem motor Python | Violaria o `RuntimeReachabilityAudit` (ADR-044) e deixaria `AutonomousEngineeringGraph.run_pipeline()` cego para Gate 1/2 programático. |
| Exigir stdin interativo obrigatório em `run_pipeline()` | Quebraria testes automatizados e execuções headless/CI; resolvido via `gate_handler` injetável com fallback não-interativo auditável. |
| Usar `SwarmCoordinator` multi-agente em todo Gate | Viola a Escada de Agência (custo/latência desnecessários); o conselheiro é determinístico no runtime local + invocável como subagente único no loop agêntico. |

## 5. Consequências, Blast Radius & Rollback

- **Blast Radius**: `models.py`, `orchestrator/{frontier_advisor,graph,anticipator,hooks_runner,swarm}.py`, `mcp/server.py`, `cli/{parser,main,commands/orchestrator}.py`, `prompt/refiner.py`, `.agents/{skills,agents,rules,orchestration}/`, `tests/`.
- **Rollback**: reverter commit/branch único de feature; todas as adições em DTOs são retrocompatíveis com defaults congelados.
