# Plano Técnico (`plan_v2`) — Sprint 2 / `IMP-0060`: Dialética Adversarial Real & Anti-Auto-Certificação

- **ADR Base**: [ADR-055-adversarial-anti-self-certification.md](../adr/ADR-055-adversarial-anti-self-certification.md)
- **Branch**: `feat/IMP-0060-adversarial-anti-self-certification`
- **Risco**: `HIGH` (oráculo de segurança, veredito de bloqueio e execução de caos)

---

## 1. Declaração do Problema & KPIs de Sucesso

O `AdversarialLoopCoordinator` aprova planos sem evidência independente: os hardenings gerados por template contêm exatamente as palavras-chave que o `re_verify()` procura, e o selo `VERIFIED` é emitido mesmo quando o ataque inicial marcou eixos como `VULNERABLE` ou quando `5/5` eixos ficaram `UNKNOWN`. Além disso, as regras são PT-BR e a Chaos Matrix é apenas texto.

**KPIs de Aceitação**:
- Plano em **inglês** com os mesmos riscos de um plano PT-BR produz o mesmo conjunto de eixos `VULNERABLE` (≥ 3/5 no fixture bilíngue).
- Hardening gerado por template, **sem** evidência independente, nunca resulta em `VERIFIED`.
- `0/5` eixos definitivos → `INSUFFICIENT_EVIDENCE` (nunca `VERIFIED`), 100% dos casos.
- `ChaosMatrixExecutor`: `DESCRIPTIVE` sempre `SKIPPED_DESCRIPTIVE`; `PYTEST_NODE`/`AST_ASSERTION` distinguem `EXECUTED_PASS`/`EXECUTED_FAIL`/`TIMEOUT` sem falso positivo.
- Suíte smoke, Ruff, Mypy, secret scan e `audit --wiring --strict` com **0 erros**.

---

## 2. Matriz de Trade-offs de Arquitetura

| Critério | Opção A (Recomendada): motor aprofundado | Opção B: juiz LLM externo | Opção C: só proibir `0/5` |
|---|---|---|---|
| **Arquitetura** | Regras bilíngues + AST + juiz local + oráculo independente | Chamada a modelo remoto | Um `if` no veredito |
| **Latência Estimada** | Baixa-média (AST < 50ms; ONNX opcional com cache) | Alta (rede + tokens) | Nula |
| **Custo / Dependências** | Zero novas dependências | Custo por chamada + credenciais | Zero |
| **Complexidade Cognitiva** | Média (mais regras e contratos) | Média-alta (prompt/parse/validação) | Baixa |
| **Tolerância a Falhas** | Alta (determinística, offline, fallback explícito) | Baixa (indisponibilidade do provedor) | Baixa (não corrige auto-prova parcial) |
| **Determinismo de Teste** | Alto | Baixo | Alto |

---

## 3. Contratos Formais & DTOs (`src/corporate_engineer/models.py`)

Todos `_FrozenDTO`, com defaults retrocompatíveis (detalhes completos no `ADR-055 §4`):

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
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
```

Extensões: `RedTeamVulnerability.evidence_kind/evidence_detail`, `RedTeamAttackReport.ast_findings`, `TranscendenceHardening.template_generated`, `ChaosTestCase.probe_kind/probe_target/executable`.

---

## 4. Modelagem de Ameaças (STRIDE) & Chaos Matrix

| Eixo STRIDE | Risco | Invariante | Cenário Chaos TDD |
|---|---|---|---|
| **Spoofing** | Juiz falso injetado se passar por oráculo independente | `judge_engine` só conta se não reutilizar texto do hardening; evidência marcada | `test_chaos_judge_cannot_certify_template_hardening` |
| **Tampering** | Finding AST mutável/corrompido entre threads | DTOs `_FrozenDTO` + `RLock` na matriz | `test_chaos_concurrent_dialectic_thread_safe` |
| **Repudiation** | `VERIFIED` sem rastro de qual fonte decidiu | `evidence_kind` em cada vulnerabilidade + narrative com cobertura | `test_chaos_verified_requires_evidence_trail` |
| **Information Disclosure** | Plano com segredo no bloco de código passa | AST + secret scanner na evidência | `test_chaos_ast_detects_secret_in_code_block` |
| **Denial of Service** | `pytest` do Chaos Matrix trava o pipeline | Executor com timeout e `kill()` em `finally` | `test_chaos_executor_timeout_is_bounded` |
| **Elevation of Privilege** | `shell=True`/`eval` no plano passam como seguros | AST detecta `shell=True`, `eval`, `pickle.loads` | `test_chaos_ast_privilege_patterns` |

Evidência real do `dialectic` (2026-12-09, `IMP-0060`, HIGH): ataque inicial `coverage=3/5` (`CONCURRENCY`, `NETWORK_TIMEOUTS`, `DATA_INTEGRITY` VULNERABLE; `FAULT_TOLERANCE`, `PRIVILEGE_MCP` UNKNOWN), `is_blocked=true`; `re_verify` devolveu `VERIFIED` com `0` residuais e `confidence=0.6` herdando os mesmos eixos VULNERABLE.

---

## 5. Estratégia de Rollback & Blast Radius

- **Blast Radius**: `orchestrator/adversarial.py`, `models.py`, `orchestrator/graph.py`, `cli/commands/orchestrator.py`, `mcp/server.py`, `prompt/refiner.py`, `tests/`.
- **Rollback**: `git revert` dos commits da branch; sem migrações ou estado persistente. Diagnóstico em runtime: `enable_semantic_judge=False` desliga o juiz sem reverter código.
- **Compatibilidade**: todos os campos novos têm default; `INSUFFICIENT_EVIDENCE` é valor adicional de enum.

---

## 6. Roteiro Cirúrgico de Execução

1. **Contratos** (`models.py`): enums e campos das §3 + exports.
2. **Regras bilíngues + AST** (`adversarial.py`): padrões EN; `_analyze_plan_ast()` extrai blocos de código cercados, `ast.parse` com guarda de sintaxe e findings por categoria.
3. **Juiz semântico default**: `enable_semantic_judge: bool | None = None`; resolução lazy com `judge_engine` injetado → `SystemOneRouter`/ONNX se disponível → `FallbackEvent` explícito; cache de instância.
4. **Oráculo independente**: `transcend()` marca `template_generated=True`; `re_verify()` ignora os próprios campos do template e exige evidência independente (AST do ataque, `evidence` humana ou cobertura real da categoria).
5. **Política de veredito**: `INSUFFICIENT_EVIDENCE` quando `0/5`; bloqueio quando cobertura `< 0.4` ou houver residual bloqueante; status propagado em `graph.py`.
6. **Chaos executável**: `ChaosMatrixExecutor` em `adversarial.py` (ou módulo próprio exportado), `pytest`/AST com timeout e `finally: kill`.
7. **6 Elos**: exports em `orchestrator/__init__.py` e `__init__.py`, CLI `dialectic --execute-chaos`, MCP `dialectic` (parâmetro opcional), domínio no `ContextAwarePromptRefiner`, testes de wiring.
8. **TDD**: nova suíte `tests/test_adversarial_anti_self_certification.py` (bilíngue, AST, template×oráculo, `0/5`, caos executável, concorrência) + ajustes de regressão.

---

## 7. Síntese Pedagógica & Defesa Staff (`staff-mentor`)

- **Camada 1 (Analogia)**: um aluno não pode corrigir a própria prova. Hoje o `transcend()` escreve a resposta e o `re_verify()` lê a mesma folha. O oráculo independente é o segundo examinador com gabarito separado.
- **Camada 2 (Deep-Dive)**: em motores de verificação, a auto-certificação nasce quando proposta e oráculo compartilham vocabulário. A correção é epistêmica, não cosmética: separar a *origem* da evidência (AST, juiz, git, humano) do *texto* justificado.
- **Camada 3 (Defesa STAR)**: Situação: selo `VERIFIED` com 3/5 eixos VULNERABLE. Ação: evidência tipada + oráculo independente + proibição de selo sem cobertura + caos executável. Resultado: veredito honesto, determinístico e offline, com testes RED → GREEN.
