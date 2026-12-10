# ADR-055: Dialética Adversarial Real & Anti-Auto-Certificação (`IMP-0060`)

- **Status**: Proposto (aguardando aprovação do Gate 1)
- **Data**: 2026-12-09
- **Ticket / Melhoria**: `IMP-0060` (Sprint 2 de `PLAN-ANTI-THEATER-SPRINTS.md`)
- **Autores**: Corp-Pipeline Master Orchestrator

---

## 1. Contexto & Evidência ao Vivo

O `AdversarialLoopCoordinator` (`src/corporate_engineer/orchestrator/adversarial.py`) é quem decide se um plano pode avançar (`VERIFIED`) ou deve voltar para hardening (`HARDEN_REQUIRED`). A execução real da tool MCP `dialectic` sobre o próprio plano desta Sprint (risco `HIGH`, `force_attack=true`) expôs a auto-certificação:

1. **Ataque inicial (Fase 1.5)**: `coverage=3/5`, eixos `CONCURRENCY`, `NETWORK_TIMEOUTS` e `DATA_INTEGRITY` marcados `VULNERABLE` (severidade máxima `CRITICAL`), `FAULT_TOLERANCE` e `PRIVILEGE_MCP` `UNKNOWN`, `is_blocked=true`.
2. **Transcendência (Fase 1.6)**: `ArchitectureTranscender.transcend()` gerou 3 hardenings a partir de `_TRANSCENDENCE_STRATEGIES` — cujos campos (`formal_invariant`, `resilience_mechanism`) são exatamente as palavras-chave procuradas por `_CATEGORY_MITIGATION_SIGNALS` no `re_verify()`.
3. **Re-verificação (Fase 1.7)**: retornou `is_blocked=false`, `0` vulnerabilidades residuais e veredito **`VERIFIED`** com `confidence_score=0.6` — enquanto o `axes_report` herdado ainda dizia `VULNERABLE` em 3 eixos.

Outros defeitos correlatos:

- `_THREAT_RULES` é majoritariamente PT-BR: planos em inglês não casam padrões, caem em `5/5 UNKNOWN` e retornam `VERIFIED` com `confidence=0.0` (apenas um aviso textual de `[SELF-CERTIFICATION RISK]`).
- `enable_semantic_judge=False` por padrão: o juiz semântico NLI nunca opina em produção.
- `ChaosTestCase` carrega apenas texto descritivo (`tdd_scenario`), sem qualquer execução verificável.

---

## 2. Requisitos Alinhados (`grill-me_v2`)

O escopo está fechado pelo ticket `IMP-0060`; a entrevista foi dispensada (`plan_v2`: bugfix/escopo 100% definido). Decisões de arquitetura:

1. **Regras bilíngues + AST estrutural**: estender `_THREAT_RULES` com equivalentes EN e adicionar análise `ast` de blocos de código embutidos no plano (ex.: `threading.Thread` sem `Lock`, `subprocess.run` sem `timeout`, `eval`/`pickle.loads`, `shell=True`, `except: pass`).
2. **Juiz semântico por padrão quando disponível**: `enable_semantic_judge: bool | None = None` resolve para `True`; usa `judge_engine` injetado, senão `SystemOneRouter`/`ONNXNLIDecisionEngine` se o artefato ONNX existir, emitindo `FallbackEvent` explícito quando indisponível. `False` continua desativando.
3. **Separação proposta × oráculo**: hardenings gerados por template recebem `template_generated=True` e **não podem provar a si mesmos** no `re_verify()`; a mitigação exige evidência independente (finding AST, cobertura de ataque ou `evidence` explícita).
4. **Proibição de `VERIFIED` sem evidência**: com `0/5` eixos definitivos, o status é **`INSUFFICIENT_EVIDENCE`**, nunca `VERIFIED`.
5. **`ChaosTestCase` executável**: `probe_kind` (`DESCRIPTIVE` | `PYTEST_NODE` | `AST_ASSERTION`), executor com timeout em subprocesso e status honesto (`EXECUTED_PASS` | `EXECUTED_FAIL` | `SKIPPED_DESCRIPTIVE` | `TIMEOUT`).

---

## 3. Opções Consideradas & Decisão Arquitetural

| Opção | Prós | Contras | Decisão |
|---|---|---|---|
| **A (Escolhida)**: aprofundar o motor existente (bilíngue + AST + juiz default + oráculo independente + política de veredito + caos executável) | Determinística, offline, sem dependências novas, corrige a causa-raiz e preserva contratos existentes | Mais superfície em `adversarial.py`/`models.py`; exige testes de regressão cuidadosos | **Aceita** |
| **B**: substituir por juiz LLM externo | Regras mais flexíveis | Não determinístico, custo por chamada, sem offline, difícil de testar | Rejeitada |
| **C**: apenas proibir `VERIFIED` com `0/5` | Correção mínima | Não impede templates que se auto-provarem com cobertura parcial (caso real: `3/5`) | Rejeitada |

---

## 4. Decisão & Contratos

### 4.1 Contratos (`models.py`, retrocompatíveis por default)

```python
class AdversarialEvidenceKind(str, Enum):
    HEURISTIC_PATTERN = "HEURISTIC_PATTERN"
    AST_STRUCTURAL = "AST_STRUCTURAL"
    SEMANTIC_JUDGE = "SEMANTIC_JUDGE"
    GIT_EVIDENCE = "GIT_EVIDENCE"
    HUMAN_EVIDENCE = "HUMAN_EVIDENCE"


class ChaosProbeKind(str, Enum):
    DESCRIPTIVE = "DESCRIPTIVE"
    PYTEST_NODE = "PYTEST_NODE"
    AST_ASSERTION = "AST_ASSERTION"


class ChaosExecutionStatus(str, Enum):
    EXECUTED_PASS = "EXECUTED_PASS"
    EXECUTED_FAIL = "EXECUTED_FAIL"
    SKIPPED_DESCRIPTIVE = "SKIPPED_DESCRIPTIVE"
    TIMEOUT = "TIMEOUT"


class ChaosExecutionResult(_FrozenDTO):
    case_id: str
    status: ChaosExecutionStatus
    duration_ms: float = 0.0
    detail: str = ""
    evidence: dict[str, Any] = Field(default_factory=dict)


class RedTeamVerdictStatus(str, Enum):
    VERIFIED = "VERIFIED"
    HARDEN_REQUIRED = "HARDEN_REQUIRED"
    REJECTED = "REJECTED"
    BYPASSED = "BYPASSED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"  # novo
```

Extensões: `RedTeamVulnerability.evidence_kind/evidence_detail`, `TranscendenceHardening.template_generated`, `ChaosTestCase.probe_kind/probe_target/executable`, `RedTeamAttackReport.ast_findings: list[str]`.

### 4.2 Comportamento

- `attack()`: união determinística de matches léxicos PT/EN e findings AST; cada categoria recebe `VULNERABLE` se qualquer fonte a apontar; `UNKNOWN` só sem evidência e sem justificativa.
- `re_verify()`: hardening `template_generated=True` não contribui para `_has_mitigation_signal` a partir dos próprios campos; exige evidência independente. Sem ela, permanece residual (`HIGH`) e bloqueia.
- `run_dialectical_loop()`: com `0/5` eixos definitivos → `INSUFFICIENT_EVIDENCE`; com `< 0.4` de cobertura → bloqueia (sem selo `VERIFIED`).
- `ChaosMatrixExecutor.execute(case)`: `PYTEST_NODE` roda `pytest <node>` com timeout; `AST_ASSERTION` valida arquivo/símbolo via AST; `DESCRIPTIVE` retorna `SKIPPED_DESCRIPTIVE` explicitamente (nunca “PASS” falso).

---

## 5. Consequências

**Positivas**: selo `VERIFIED` passa a exigir evidência independente; planos em inglês têm a mesma cobertura que PT; o juiz semântico participa por padrão; a Chaos Matrix deixa de ser descritiva.

**Negativas / Riscos**: planos puramente textuais podem voltar `HARDEN_REQUIRED` com mais frequência (intencional: é a ausência de evidência que bloqueia). Mitigação: evidência explícita do humano via `evidence` e escape `enable_semantic_judge=False` para diagnóstico. Latência extra do ONNX no juiz: mitigada por cache de instância e fallback rápido.

**Blast Radius**: `orchestrator/adversarial.py`, `models.py`, `cli/commands/orchestrator.py`, `mcp/server.py`, `orchestrator/graph.py` (consumo do status), `prompt/refiner.py` (se novos termos) e testes.

**Rollback**: `git revert` dos commits da branch `feat/IMP-0060-adversarial-anti-self-certification`; nenhum estado persistente ou migração.

---

## 6. Follow-ups

- Executar a Chaos Matrix real no CI (não só no plano) após estabilização.
- Reavaliar threshold/probabilidade do juiz NLI com o split maior (`ADR-048` / item 12 do `state.md`).

## 7. Referências

- `docs/plans/PLAN-ANTI-THEATER-SPRINTS.md` (Sprint 2)
- `docs/plans/PLAN-IMP-0060-adversarial-anti-self-certification.md`
- `ADR-046` (verificação honesta), `ADR-028` (motor adversarial original)
