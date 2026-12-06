# Plano Técnico (`IMP-0059` / `ADR-049`) — Skill `o-que-voce-faria`, Subagente `frontier-staff-advisor` & Automação nos Gates 1 e 2

- **Status**: `IMPLEMENTED` (`feat/IMP-0059-frontier-advisor-gates`, Pre-Flight 576/576 PASS em `2026-12-06`)
- **ADR**: [ADR-049](docs/adr/ADR-049-o-que-voce-faria-skill-and-frontier-advisor-gate-integration.md)
- **Branch atual**: `main` (criar `feat/IMP-0059-frontier-advisor-gates` após confirmação do Gate 1)

---

## 1. Objetivo do Usuário

1. Instalar a skill **`o-que-voce-faria`** (nível Staff+ Software Engineer × PhD em IA de Fronteira) em `.agents/skills/o-que-voce-faria/` (como skill `DAILY`).
2. Criar o subagente/persona **`frontier-staff-advisor`** que aplica essa skill.
3. Integrar esse subagente **automaticamente ao pipeline principal** (`AutonomousEngineeringGraph`, `ProactiveAnticipator`/`PreInvocation`, `SwarmCoordinator`, `CorporateEngineerMCPServer` e regras `corp-pipeline`), de modo que ao atingir **Gate 1** e **Gate 2**, o subagente já responda ao gate com parecer completo e recomendação (`CONFIRM` / `DENY` / `REPROMPT`), deixando ao humano apenas **confirmar, negar ou enviar outro prompt**.

---

## 2. Especificação Completa dos Entregáveis

### 2.1 Skill `DAILY` (`.agents/skills/o-que-voce-faria/`)
Arquivos a criar (conforme versão endurecida no Pass 4 do Metaprompt v2):
- `.agents/skills/o-que-voce-faria/SKILL.md` (frontmatter YAML + Fase 0 Desambiguação + Protocolo em 6 Etapas + Rótulos Epistêmicos + Travas Negativas)
- `.agents/skills/o-que-voce-faria/references/decision-matrices.md`
- `.agents/skills/o-que-voce-faria/references/failure-taxonomy.md`
- `.agents/skills/o-que-voce-faria/references/eval-and-redteam.md`
- `.agents/skills/o-que-voce-faria/references/anti-patterns.md`
- `.agents/skills/o-que-voce-faria/examples/worked-dilemmas.md`

### 2.2 Subagente & Registros (`.agents/`)
- Criar `.agents/agents/frontier-staff-advisor.md` (persona que aplica `o-que-voce-faria` nos Gates 1 e 2 com resposta estruturada pronta para `CONFIRMAR` / `NEGAR` / `OUTRO PROMPT`).
- Atualizar `.agents/orchestration/agent-registry.md` (adicionar `frontier-staff-advisor`).
- Atualizar `.agents/orchestration/skills-registry.md` (`22 -> 23` skills `DAILY`).
- Atualizar `.agents/ecc-install-state.json` (`agents` + `daily_skills`).
- Atualizar `tests/test_p3_immutability_and_skills_curation.py` (`CURATED_DAILY_SKILLS` com `"o-que-voce-faria"`, total `332 -> 333` se necessário).
- Atualizar `.agents/rules/corp-pipeline-orchestrator.md` e `.agents/skills/corp-pipeline/SKILL.md`:
  - Disparo automático obrigatório do `frontier-staff-advisor` no Gate 1 e Gate 2 antes de aguardar decisão humana (`confirmar` / `negar` / `outro prompt`).

### 2.3 Contratos DTO (`src/corporate_engineer/models.py`)
Todos herdam `_FrozenDTO` (`frozen=True`):
- `GatePhase(str, Enum)`: `GATE_1`, `GATE_2`
- `HumanGateAction(str, Enum)`: `CONFIRM`, `DENY`, `REPROMPT`
- `GateAdvisoryReport(_FrozenDTO)`: `gate_phase`, `ticket_id`, `agency_degree` (`0..4`), `recommended_action: HumanGateAction`, `physics_and_invariants`, `boring_tech_check`, `decision_t0`, `pareto_summary`, `falsification_triggers`, `eval_and_redteam_plan`, `epistemic_labels`, `evidence_files`, `human_prompt_summary`
- `GateHumanDecision(_FrozenDTO)`: `gate_phase`, `action: HumanGateAction`, `new_prompt: str = ""`, `decided_by: str = "human"`, `rationale: str = ""`
- Extensões retrocompatíveis com default:
  - `AgentState`: `gate_1_advisory: GateAdvisoryReport | None = None`, `gate_2_advisory: GateAdvisoryReport | None = None`, `gate_history: list[GateHumanDecision] = Field(default_factory=list)`
  - `AnticipationPlan`: `frontier_advisory: GateAdvisoryReport | None = None`, `frontier_advisory_summary: str = ""`

### 2.4 Motor & Integração nos 6 Elos (`src/corporate_engineer/`)
1. **Motor**: `src/corporate_engineer/orchestrator/frontier_advisor.py` (`FrontierStaffAdvisorEngine` com `advise_gate_1(...)`, `advise_gate_2(...)`, `format_markdown(...)`, `format_compact_hook_tag(...)`), ancorado em `CachedASTCodebaseIndexer` e `BlastRadiusAnalyzer`.
2. **Grafo Principal (`src/corporate_engineer/orchestrator/graph.py`)**:
   - Métodos `step_gate_1()` e `step_gate_2()` com spans OTel (`dag.gate.1.advisory`, `dag.gate.2.advisory`) e checkpoints.
   - `run_pipeline(..., gate_handler: Callable[[GateAdvisoryReport], GateHumanDecision] | None = None, max_reprompts: int = 2)`:
     - **Gate 1** executa automaticamente após `step_reverify` e antes de `step_tdd`.
     - **Gate 2** executa automaticamente após `step_audit` e antes de `DELIVER` / `generate_pr_url`.
     - `CONFIRM` → avança; `DENY` ou exceção no `gate_handler` → **fail-closed** (`GATE_1_DENIED` / `GATE_2_DENIED`, `needs_human_approval=True`, zero push); `REPROMPT` → limitado por `max_reprompts=2` (`GATE_REPROMPT_LIMIT` ou re-planejamento limitado).
     - Quando `gate_handler=None` e `auto_deliver=True`, mantém retrocompatibilidade dos testes headless existentes enquanto popula `gate_1_advisory` / `gate_2_advisory`.
3. **Loop Vivo / Hooks (`anticipator.py`, `hooks_runner.py`)**:
   - `ProactiveAnticipator` acopla `FrontierStaffAdvisorEngine` e `PreInvocation` emite tag compacta dentro de `<= 300` chars.
4. **Swarm (`swarm.py`)**:
   - Adicionar `"frontier-staff-advisor"` em `ROLE_SPECIALIZATIONS` e `_DETERMINISTIC_ANALYZER_ROLES`.
5. **MCP (`mcp/server.py`)**:
   - Registrar tool read-only `frontier_advise` (`mutating=False`) com confinamento `resolve().relative_to(workspace_root)` em `target_files`.
6. **CLI, Refiner & Exports**:
   - CLI `gate-advise` em `cli/commands/orchestrator.py` + `cli/parser.py` + `cli/main.py` (e flag opcional `--interactive-gates` em `run`).
   - Domínio `"advisor"` / termos (`gate 1`, `gate 2`, `frontier`, `pareto`, `o que voce faria`) em `prompt/refiner.py`.
   - Exportar `FrontierStaffAdvisorEngine` em `orchestrator/__init__.py` e `__init__.py`.

---

## 3. Protocolo de Retomada no OpenCode (Shift-Left TDD)

1. Confirmar aprovação do **Gate 1** com o usuário.
2. Criar branch `feat/IMP-0059-frontier-advisor-gates` a partir de `main`.
3. **Fase 2 (TDD RED)**: criar `tests/test_frontier_advisor_and_gates.py` (incluindo Chaos Tests de exceção fail-closed no `gate_handler`, limite de `max_reprompts`, concorrência/imutabilidade `_FrozenDTO`, e path traversal no MCP `frontier_advise`) e comprovar falha antes da implementação.
4. **Fase 3 (GREEN)**: instalar skill, subagente, registros, motor e integrações nos 6 elos.
5. **Fase 4 (Pre-Flight)**: `.venv\Scripts\pytest`, `ruff check .`, `ruff format --check .`, `mypy .`, `secret_scanner.py .`, `audit --wiring --strict`.
6. **Fase 5 & 6 (Gate 2 + Push + PR + Turnover `state.md`)**.
