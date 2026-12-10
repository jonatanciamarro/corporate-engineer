# ADR-060: Swarm Ativo nos Gates & Integração ECC (`IMP-0067`)

- **Status**: Aceito (Gate 1 aprovado em 2026-12-10)
- **Data**: 2026-12-10
- **Ticket / Melhoria**: `IMP-0067`
- **Autores**: Corp-Pipeline Master Orchestrator

---

## 1. Contexto & Evidência

1. **Swarm só sob demanda**: `SwarmCoordinator` é instanciado apenas na CLI `swarm` (`cli/commands/orchestrator.py:456`) e na tool MCP `swarm_consensus` (`mcp/server.py:1060`). O pipeline `run` e os Gates nunca o chamam.
2. **ECC referenciado, não consumido**: `.agents/agents/*.md` (11 agentes), `.agents/skills` (23 `DAILY` + 310 `LIBRARY`) e `.agents/workflows` (18) são citados por registros e regras, mas o `SwarmCoordinator` usa strings hardcoded (`ROLE_SPECIALIZATIONS`) e não roteia skills nem carrega contratos de agente.
3. **Gate uniperspectiva**: `step_gate_1`/`step_gate_2` executam frontier advisor + mentor, sem revisão multi-perspectiva do swarm.
4. **Medição de uso do ECC (2026-12-10)**: todas as 23 skills `DAILY` têm ao menos 1 referência, mas a cauda tem 1 (`agentic-engineering`, `verification-loop`, `mcp-server-patterns`, `conventional-commit-review`, `architecture-decision-records`); as 310 `LIBRARY` não têm uso automático. O ECC do harness foi atualizado para 2.2.3 (perfil `developer`) em 2026-12-10.

## 2. Requisitos Alinhados (`grill-me_v2`, 2026-12-10)

1. **Dentro do Gate**: o swarm roda em `step_gate_1`/`step_gate_2`, após o parecer do frontier advisor e antes do mentor, e o consenso é anexado ao `GateAdvisoryReport`. A ordem do `PhaseContractAuditor` é preservada.
2. **Agentes como contrato com fallback**: `SwarmMember.role_contract` carregado de `.agents/agents/<role>.md` (confinado); `ROLE_SPECIALIZATIONS` permanece como fallback quando o arquivo não existe.
3. **Skills roteadas**: `SystemOneSkillRouter` ranqueia `DAILY`+`LIBRARY` por tarefa, injeta as top 2 (trecho do `SKILL.md`) no contrato do membro e registra `selected_skills` no resultado.
4. **Workflows como prompts MCP**: subconjunto curado de 8 (`pipeline`, `plan`, `review`, `python-review`, `test-coverage`, `feature-dev`, `sysinit`, `preflight`) via `prompts/list` + `prompts/get`.
5. **Consenso governa o Gate**: consenso `REJECTED` rebaixa a recomendação para `REPROMPT` (ou `DENY` se houver papel crítico `SKIPPED`), registrado no advisory; o humano ainda pode sobrepor explicitamente.

## 3. Opções Consideradas & Decisão

| Opção | Prós | Contras | Decisão |
|---|---|---|---|
| **A (Escolhida)**: swarm dentro dos Gates consumindo agentes/skills/workflows do ECC | Ativa o subsistema já existente, dá revisão multi-perspectiva e preserva contratos de fase | Mais acoplamento grafo↔swarm e latência no Gate | **Aceita** |
| **B**: manter swarm só em CLI/MCP | Zero risco | Nunca participa do pipeline (teatro de capacidade) | Rejeitada |
| **C**: nova fase `SWARM_REVIEW` no FSM | Explícita | Muda o contrato de fases e o grafo inteiro | Rejeitada |

## 4. Decisão & Contratos

```python
class SwarmGateOutcome(str, Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    INSUFFICIENT = "INSUFFICIENT"


class SwarmMember(_FrozenDTO):
    # campos existentes preservados...
    role_contract: str = ""
    selected_skills: list[str] = Field(default_factory=list)


class SwarmTaskResult(_FrozenDTO):
    # campos existentes preservados...
    selected_skills: list[str] = Field(default_factory=list)


class GateAdvisoryReport(_FrozenDTO):
    # campos existentes preservados...
    swarm_executed: bool = False
    swarm_consensus_summary: str = ""
    swarm_roles_skipped: int = 0
```

Comportamento:
- `SwarmCoordinator._load_role_contract(role)`: resolve `.agents/agents/<role>.md` confinado ao workspace; ausente → `ROLE_SPECIALIZATIONS` (fallback declarado no output).
- `SwarmCoordinator._route_skills(prompt, limit=2)`: usa o `SystemOneSkillRouter`; falha do router nunca quebra a tarefa (degrada para lista vazia com nota).
- `step_gate_1/2`: após o advisory, executa `run_consensus` com papéis `architect`, `security-reviewer`, `tdd-guide` e um `role_executor` determinístico que consome contrato + skills; anexa o resumo ao advisory via `model_copy`.
- Rebaixamento: `REJECTED` + `skipped > 0` → `DENY`; `REJECTED` → `REPROMPT`; `APPROVED` → inalterado.
- `CorporateEngineerMCPServer`: `prompts/list` e `prompts/get` para os 8 workflows curados, com path confinado e `arguments` tipados.

## 5. Consequências, Blast Radius & Rollback

- **Positivas**: o ECC passa a ser consumido em runtime (agentes, skills e workflows), o Gate ganha múltiplas perspectivas e o consenso tem efeito real.
- **Negativas / Riscos**: latência extra no Gate (análises determinísticas, sem LLM); skills roteadas podem poluir o contexto (limitado a 2 e truncado); consenso `STATIC_PROXY` não é agente real (documentado).
- **Blast Radius**: `orchestrator/{swarm,graph}.py`, `mcp/server.py`, `models.py`, `system_one/skill_router.py` (consumo), `cli/commands/orchestrator.py`, `tests/`.
- **Rollback**: `git revert` dos commits da branch `feat/IMP-0067-swarm-active-gates-ecc`; `SwarmCoordinator(hub=..., role_executor=...)` explícitos preservam o comportamento anterior.

## 6. Follow-ups

- Executor generativo real (LLM) para elevar `STATIC_PROXY` a `AGENT_EXECUTED` quando houver provedor.
- Reconciliar o `.agents` vendorizado com o ECC 2.2.3 recém-instalado no harness.

## 7. Referências

- `docs/plans/PLAN-ANTI-THEATER-SPRINTS.md`, `docs/plans/PLAN-IMP-0067-swarm-active-gates-ecc.md`
- `ADR-016` (swarm), `ADR-034` (executores plugáveis), `ADR-045` (skill router)
