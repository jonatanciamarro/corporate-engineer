# Plano Técnico (`plan_v2`) — `IMP-0066`: Dialética Orientada a Evidência

- **ADR Base**: [ADR-059-evidence-driven-dialectic.md](../adr/ADR-059-evidence-driven-dialectic.md)
- **Branch**: `feat/IMP-0066-evidence-driven-dialectic`
- **Risco**: `HIGH` (oráculo de segurança, execução de probes e veredito de bloqueio)

---

## 1. Declaração do Problema & KPIs

A Fase 1.6→1.7 gera templates fixos e valida o texto da própria proposta; a rodada 2 repete sem novidade. O objetivo é ancorar o veredito em artefatos executáveis.

**KPIs**:
- Hardening sem probe executável **nunca** resulta em `VERIFIED` (100%).
- Probe `RED` (vulnerabilidade reproduzida) bloqueia; `GREEN` (mitigação presente) é o único aceite.
- Arquivo inválido/fora do workspace → `ERROR`, nunca `GREEN`.
- Rodada 2 só executa se o digest de evidência mudar; caso contrário encerra em `HARDEN_REQUIRED`.
- Juiz NLI nunca converte `UNKNOWN` em `MITIGATED` nem eleva para `VERIFIED`.
- Suíte completa, Ruff, Mypy, secrets e wiring estrito com **0 erros**.

---

## 2. Matriz de Trade-offs

| Critério | A (Recomendada): probes RED→GREEN | B: texto + probe secundário | C: dialética corrige código |
|---|---|---|---|
| **Arquitetura** | Oráculo por artefato + grafo consumindo GREEN | Evidência anexa | Oráculo e implementador juntos |
| **Latência** | Baixa (AST local; pytest quando houver node) | Baixa | Alta |
| **Custo** | Zero dependências | Zero | Zero |
| **Complexidade** | Média-alta | Baixa | Alta e perigosa |
| **Tolerância a Falhas** | Alta (timeout + erro explícito) | Média | Baixa |
| **Garantia real** | Alta | Baixa | Falsa (auto-certificação) |

---

## 3. Contratos Formais & DTOs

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

Extensões: `RedTeamAttackReport.evidence_chain: list[EvidenceRecord]`, `TranscendenceHardening.probe: HardeningProbe | None`, `AdversarialVerdict.evidence_digest: str`.

---

## 4. STRIDE & Chaos Matrix

| Eixo | Risco | Invariante | Cenário TDD |
|---|---|---|---|
| **Spoofing** | Probe sintético finge GREEN | Regra AST aplicada ao arquivo real e sinal RED explícito | `test_probe_red_blocks_hardening` |
| **Tampering** | Evidência alterada entre rodadas | Digest SHA-256 da cadeia ordenada | `test_round_two_short_circuits_on_same_digest` |
| **Repudiation** | Veredito sem rastro | `evidence_chain` com origem e detalhe em cada achado | `test_verdict_carries_evidence_chain` |
| **Information Disclosure** | Probe lê fora do workspace | Path confinement no `ProbeRunner` | `test_probe_rejects_path_traversal` |
| **Denial of Service** | pytest node trava | Timeout no executor | `test_probe_timeout_is_bounded` |
| **Elevation** | NLI rebaixa evidência AST | Juiz só atua sem AST/teste | `test_judge_never_downgrades_ast_evidence` |

---

## 5. Rollback & Blast Radius

- **Blast Radius**: `orchestrator/adversarial.py`, `models.py`, `orchestrator/graph.py`, `mcp/server.py`, `cli/commands/orchestrator.py`, `tests/`.
- **Rollback**: `git revert` dos commits da branch; `enable_semantic_judge=False` desliga só o NLI.
- **Compatibilidade**: campos novos com default; `ProbeOutcome.SKIPPED` preserva o comportamento neutro quando não há alvo.

---

## 6. Roteiro Cirúrgico

1. **Contratos** (`models.py`): enums e DTOs + extensões retrocompatíveis.
2. **ProbeRunner** (`adversarial.py`): regras AST por categoria, path confinement, timeout e resultado tipado.
3. **Attack**: popular `evidence_chain` (heurística, AST, git) e `evidence_digest`.
4. **Transcendence**: gerar probe por vulnerabilidade a partir de `target_files`; sem alvo → `SKIPPED`.
5. **Re-verify**: aceitar apenas probe `GREEN`; curto-circuito por digest na rodada 2; NLI só como filtro.
6. **Grafo**: após `IMPLEMENT`, re-executar os probes e exigir GREEN antes do Gate 2.
7. **6 Elos**: export, CLI `--target-files`, MCP `target_files`, refiner, testes e wiring audit.
8. **TDD**: `tests/test_evidence_driven_dialectic.py` cobrindo cada categoria de probe, digest, NLI, path confinement, timeout e concorrência.

---

## 7. Síntese Pedagógica (`staff-mentor`)

- **Analogia**: um laudo médico não vale porque o próprio médico que operou escreveu “deu certo” — vale pelo exame (probe) antes e depois.
- **Deep-dive**: separar o *oráculo* (evidência) do *proponente* (hardening) e do *implementador* (grafo) é o que impede auto-certificação; o digest evita rodadas idênticas.
- **STAR**: Situação: selo herdado com 1/5 eixos. Ação: probe executável RED→GREEN + cadeia tipada + curto-circuito. Resultado: veredito honesto e determinístico.
