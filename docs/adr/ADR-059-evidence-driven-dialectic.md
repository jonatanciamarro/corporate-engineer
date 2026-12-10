# ADR-059: Dialética Orientada a Evidência (`IMP-0066`)

- **Status**: Aceito (Gate 1 aprovado em 2026-12-10)
- **Data**: 2026-12-10
- **Ticket / Melhoria**: `IMP-0066` (backlog, origem na análise do `IMP-0065`)
- **Autores**: Corp-Pipeline Master Orchestrator

---

## 1. Contexto & Evidência

O loop adversarial ainda tem uma perna teatral: `ArchitectureTranscender.transcend()` emite templates fixos e o `re_verify()` valida o texto da própria proposta. A rodada 2 só roda de novo porque `_MAX_DIALECTICAL_ROUNDS = 2`, mas gera os mesmos templates sem evidência nova.

Medições reais (2026-12-10):
- Plano da Sprint 5: ataque `1/5`, `HARDEN_REQUIRED`, `confidence=0.2`, residual de template sem evidência independente.
- O `re_verify` herda o `axes_report` VULNERABLE do ataque e, ainda assim, não pode certificar porque não há prova de mitigação.
- O juiz NLI é um classificador de texto: pode reduzir falso positivo, mas não é oráculo de segurança.

## 2. Requisitos Alinhados (`grill-me_v2`, 2026-12-10)

1. **Hardening = prova executável**: cada hardening carrega um probe (`AST_ASSERTION` ou `PYTEST_NODE`) e o sinal de RED esperado. Sem probe executável, não há certificação.
2. **Separar RED de GREEN**: a dialética executa os probes no workspace atual para provar RED (vulnerabilidade reproduzida) e retorna `HARDEN_REQUIRED` com a matriz. Depois do `IMPLEMENT` do grafo, o próprio grafo re-executa os probes e exige GREEN antes do Gate 2. A dialética nunca edita código.
3. **Cadeia de evidência tipada**: cada achado carrega origem (`HEURISTIC`, `AST`, `TEST_RESULT`, `GIT`, `HUMAN`) e detalhe; o veredito é derivado dessa cadeia.
4. **Curto-circuito por digest**: a rodada 2 só existe se o conjunto de evidência mudou; sem novidade, encerra imediatamente em `HARDEN_REQUIRED`.
5. **Juiz NLI só como filtro de falso positivo**: pode rebaixar `VULNERABLE → MITIGATED` apenas quando não houver evidência AST/teste para o eixo; nunca eleva para `VERIFIED`.

## 3. Opções Consideradas & Decisão

| Opção | Prós | Contras | Decisão |
|---|---|---|---|
| **A (Escolhida)**: probes executáveis com RED na dialética e GREEN no grafo, cadeia de evidência tipada e curto-circuito | Prova real, determinística e offline; fecha a auto-certificação | Mais superfície em `adversarial.py`/`models.py` e integração com o grafo | **Aceita** |
| **B**: manter texto + probe como evidência secundária | Simples | Não prova mitigação; continua template | Rejeitada |
| **C**: dialética aplica as correções sozinha | Fecha o loop | Mistura oráculo e implementador; repete a auto-certificação | Rejeitada |

## 4. Decisão & Contratos

```python
class EvidenceRecordKind(str, Enum):
    HEURISTIC = "HEURISTIC"
    AST = "AST"
    TEST_RESULT = "TEST_RESULT"
    GIT = "GIT"
    HUMAN = "HUMAN"


class EvidenceRecord(_FrozenDTO):
    kind: EvidenceRecordKind
    source: str
    detail: str
    digest: str = ""


class ProbeOutcome(str, Enum):
    RED = "RED"
    GREEN = "GREEN"
    ERROR = "ERROR"
    SKIPPED = "SKIPPED"


class HardeningProbe(_FrozenDTO):
    vulnerability_id: str
    probe_rule: str
    probe_target: str
    outcome: ProbeOutcome = ProbeOutcome.SKIPPED
    detail: str = ""
```

Extensões retrocompatíveis: `RedTeamAttackReport.evidence_chain`, `TranscendenceHardening.probe`, `AdversarialVerdict.evidence_digest`.

Comportamento:
- `ProbeRunner(workspace_root).run(probe)`: resolve o alvo dentro do workspace, faz `ast.parse` e aplica a regra estrutural da categoria (ex.: `Thread` sem `Lock` → RED; `subprocess` sem `timeout` → RED; `eval`/`shell=True` → RED). Arquivo inválido/fora do workspace → `ERROR`, nunca GREEN.
- `re_verify()`: hardening com probe ausente, `RED`, `ERROR` ou `SKIPPED` permanece residual; só `GREEN` conta como mitigação. Texto não vale mais como prova.
- `run_dialectical_loop(..., target_files=...)`: gera probes a partir dos arquivos-alvo; sem alvos, probes são `SKIPPED` e o veredito não pode ser `VERIFIED`.
- Digest = SHA-256 ordenado da cadeia de evidência; se a rodada 2 tiver o mesmo digest, curto-circuita.

## 5. Consequências, Blast Radius & Rollback

- **Positivas**: veredito ancorado em artefatos; rodada 2 deixa de ser repetição; o grafo só entrega com GREEN comprovado.
- **Negativas / Riscos**: planos sem arquivos-alvo passam a bloquear sempre (intencional); probes AST dependem da qualidade das regras (mitigado por testes de cada categoria). Latência do parse AST é baixa.
- **Blast Radius**: `orchestrator/adversarial.py`, `models.py`, `orchestrator/graph.py`, `mcp/server.py`, `cli/commands/orchestrator.py`, `tests/`.
- **Rollback**: `git revert` dos commits da branch `feat/IMP-0066-evidence-driven-dialectic`; `enable_semantic_judge=False` desliga só o NLI.

## 6. Follow-ups

- Registrar os probes na Chaos Matrix executável e no relatório do Gate 2.
- Reavaliar thresholds do juiz NLI com o split maior (`ADR-048`).

## 7. Referências

- `ADR-055` (anti-auto-certificação), `ADR-057` (TDD/chaos executor), `ADR-058` (contratos executáveis)
