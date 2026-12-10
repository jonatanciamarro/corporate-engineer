# Plano Técnico (`plan_v2`) — `IMP-0067`: Swarm Ativo nos Gates & Integração ECC

- **ADR Base**: [ADR-060-swarm-active-gates-and-ecc-integration.md](../adr/ADR-060-swarm-active-gates-and-ecc-integration.md)
- **Branch**: `feat/IMP-0067-swarm-active-gates-ecc`
- **Risco**: `HIGH` (Gates de decisão, consenso multiagente e carregamento de contratos)

---

## 1. Declaração do Problema & KPIs

O swarm existe, mas nunca participa do pipeline, e o ECC (agentes, skills, workflows) é referenciado sem ser consumido em runtime. O objetivo é ativar o swarm nos Gates com ECC real e consenso com efeito.

**KPIs**:
- Gate 1/2 executa o swarm e anexa `swarm_executed=True` + resumo ao advisory em 100% das execuções.
- Papel crítico `SKIPPED` nunca resulta em consenso `APPROVED` nem em recomendação `CONFIRM`.
- Consenso `REJECTED` rebaixa a recomendação (`REPROMPT`/`DENY`) e fica registrado; override humano explícito continua possível.
- `role_contract` é carregado de `.agents/agents/<role>.md` quando existe e o fallback é declarado no output.
- Roteamento injeta no máximo 2 skills truncadas e registra `selected_skills`.
- `prompts/list` + `prompts/get` servem os 8 workflows curados com path confinado.
- Suíte completa, Ruff, Mypy, secrets e wiring estrito com **0 erros**.

---

## 2. Matriz de Trade-offs

| Critério | A (Recomendada): swarm nos Gates + ECC runtime | B: swarm só CLI/MCP | C: nova fase SWARM_REVIEW |
|---|---|---|---|
| **Arquitetura** | Integração no Gate preservando contrato de fases | Nenhuma | Muda o FSM |
| **Latência** | Média (análises no Gate) | Nula | Média-alta |
| **Custo** | Zero novas dependências | Zero | Zero |
| **Complexidade** | Média-alta | Baixa | Alta |
| **Garantia real** | Alta (consenso com efeito) | Baixa | Alta |
| **Risco de regressão** | Médio (grafo) | Baixo | Alto |

---

## 3. Contratos Formais & DTOs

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

---

## 4. STRIDE & Chaos Matrix

| Eixo | Risco | Invariante | Cenário TDD |
|---|---|---|---|
| **Spoofing** | Papel SKIPPED finge aprovação | Consenso APPROVED exige skipped=0 | `test_consensus_never_approves_with_skipped_role` |
| **Tampering** | Contrato de agente fora do workspace | Path confinado em `_load_role_contract` | `test_role_contract_rejects_traversal` |
| **Repudiation** | Gate sem rastro do swarm | Campos do consenso no advisory | `test_gate_advisory_records_swarm_consensus` |
| **Information Disclosure** | Skill inteira injetada | Truncar trecho e limitar a 2 | `test_skill_injection_is_bounded` |
| **Denial of Service** | Router lento/travado no Gate | Falha do router degrada com nota, sem quebrar | `test_skill_router_failure_degrades_gracefully` |
| **Elevation of Privilege** | Consenso REJECTED ignorado | Rebaixamento de recomendação registrado | `test_rejected_swarm_downgrades_gate_recommendation` |

**Chaos Matrix**: 8 consensos concorrentes, papel com contrato inexistente, skill router lançando exceção, workflow fora do workspace em `prompts/get`.

---

## 5. Rollback & Blast Radius

- **Blast Radius**: `orchestrator/{swarm,graph}.py`, `mcp/server.py`, `models.py`, `cli/commands/orchestrator.py`, `tests/`.
- **Rollback**: `git revert` dos commits da branch; `SwarmCoordinator(hub=..., role_executor=...)` explícitos reproduzem o comportamento anterior.
- **Compatibilidade**: campos novos têm default; `prompts/*` são métodos adicionais do servidor MCP.

---

## 6. Roteiro Cirúrgico

1. **Contratos** (`models.py`): `SwarmGateOutcome`, `role_contract`/`selected_skills`, campos do advisory.
2. **Swarm** (`orchestrator/swarm.py`): `_load_role_contract`, `_route_skills`, `role_executor` determinístico, contagens/proveniência já existentes.
3. **Gate** (`orchestrator/graph.py`): executar o swarm após advisory, antes do mentor; anexar e rebaixar recomendação.
4. **MCP** (`mcp/server.py`): `prompts/list` + `prompts/get` para os 8 workflows com path confinado.
5. **Wiring**: exports, CLI (flags de revisão), refiner, testes e auditoria.
6. **TDD**: `tests/test_swarm_gate_ecc_integration.py` cobrindo Gate, consenso, contratos, skills, prompts, concorrência e caos.

---

## 7. Síntese Pedagógica (`staff-mentor`)

- **Analogia**: um comitê de revisão que existe no organograma mas nunca é convocado; agora ele é chamado antes da assinatura do diretor, lê os dossiês certos (agentes/skills) e seu parecer muda a decisão.
- **Deep-dive**: integrar no Gate preservando a ordem de fases evita regressão estrutural; carregar contratos com path confinado e injetar skills truncadas mantém segurança e custo de contexto sob controle.
- **STAR**: Situação: swarm e ECC ociosos, Gate uniperspectiva. Ação: consenso no Gate + contratos de agente + skill routing + prompts MCP. Resultado: capacidade ativa, auditável e sem novas dependências.
