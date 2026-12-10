# PR-CORP-060 -- feat(adversarial): IMP-0060 -- Dialética Adversarial Real & Anti-Auto-Certificação (ADR-055)

> **Branch**: `feat/IMP-0060-adversarial-anti-self-certification`
> **Base**: `main` (`216c55a`, pós-merge `PR #68`)
> **ADR**: `docs/adr/ADR-055-adversarial-anti-self-certification.md`
> **Plano**: `docs/plans/PLAN-IMP-0060-adversarial-anti-self-certification.md`
> **Data**: `2026-12-09`
> **Pre-Flight**: `APPROVED (smoke 467 passed / 223 slow deselected | Ruff 0 [277] | Mypy 0 [150] | Secrets 0 | audit --reality PASS [6 REAL_ENFORCED + 1 DETERMINISTIC_PROXY] | audit --wiring --strict PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0060` |
| Categoria | `SECURITY` / `RELIABILITY` / `ORCHESTRATION` |
| Título | Dialética Adversarial Real & Anti-Auto-Certificação (Sprint 2) |
| ADR | `ADR-055` |
| Branch | `feat/IMP-0060-adversarial-anti-self-certification` |
| Risco | `HIGH` (oráculo de segurança e veredito de bloqueio) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Smoke (`pytest -m "not slow"`) | PASS | `467 passed, 223 deselected in 59.94s` |
| Ruff check / format | PASS | `All checks passed!` / `277 files already formatted` |
| Mypy | PASS | `0 issues` em `150` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Reality Audit | PASS | `6 REAL_ENFORCED` + `1 DETERMINISTIC_PROXY` |
| Wiring / Reachability | PASS | `audit --wiring --strict --test-marker "not slow"` PASS |

## 3. Evidência do Defeito (antes)

Execução real da tool MCP `dialectic` sobre o plano da Sprint 2 (`HIGH`, `force_attack=true`):

- Ataque inicial: `coverage=3/5` (`CONCURRENCY`, `NETWORK_TIMEOUTS`, `DATA_INTEGRITY` = `VULNERABLE`; `FAULT_TOLERANCE`, `PRIVILEGE_MCP` = `UNKNOWN`), `is_blocked=true`.
- Transcendência: hardenings gerados por template.
- Re-verificação: `is_blocked=false`, `0` residuais, **`VERIFIED`** com `confidence=0.6` herdando os mesmos eixos `VULNERABLE`.

## 4. Resumo das Mudanças

1. **Regras bilíngues PT/EN + AST estrutural** (`adversarial.py`): `_EN_THREAT_PATTERNS` complementam `_THREAT_RULES`; `_analyze_plan_ast()` extrai blocos de código cercados e detecta `Thread` sem `Lock`, `subprocess`/`requests` sem `timeout`, `shell=True`, `eval`/`exec`/`os.system`, `pickle.loads`/`yaml.load`, `except` silencioso e defaults mutáveis. Findings viram `RedTeamAttackReport.ast_findings` e são evidência dura (não rebaixada pelo juiz NLI).
2. **Juiz semântico por padrão com fallback explícito**: `enable_semantic_judge: bool | None = None` resolve para `True`; prioriza `judge_engine` injetado e depois `router`; sem engine emite `FallbackEvent` estruturado (uma vez por instância) e mantém a heurística. A narrative só anuncia modo híbrido quando o juiz está realmente disponível.
3. **Oráculo independente** (`TranscendenceHardening.template_generated`): hardenings gerados por `ArchitectureTranscender.transcend()` não podem se auto-provar no `re_verify()`; a mitigação exige evidência externa (AST do ataque ou `independent_evidence` explícita). A arquitetura resumida deixou de se apresentar como “verificada”.
4. **Política de veredito honesta**: `0/5` eixos definitivos → `INSUFFICIENT_EVIDENCE`; cobertura `< 0.4` ou residual bloqueante → `HARDEN_REQUIRED`; nunca `VERIFIED` sem evidência. `independent_evidence` propagada no `AdversarialLoopCoordinator`.
5. **Chaos Matrix executável**: `ChaosMatrixExecutor` executa `PYTEST_NODE` (subprocesso com timeout), `AST_ASSERTION` (`<path>::<symbol>` confinado ao workspace) e devolve `SKIPPED_DESCRIPTIVE` para casos sem probe; status `EXECUTED_PASS` / `EXECUTED_FAIL` / `TIMEOUT` são honestos.
6. **6 Elos**: exports em `orchestrator/__init__.py` e `corporate_engineer/__init__.py`, CLI `dialectic --execute-chaos`, MCP `dialectic.execute_chaos`, testes dedicados e wiring audit.

## 5. Contratos (retrocompatíveis)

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

## 6. Evidências de Teste (Fases 2 & 3 - Shift-Left TDD)

- [x] **RED**: `ImportError` dos novos contratos antes da implementação; 4 falhas de comportamento no primeiro ciclo.
- [x] **GREEN**: `16 passed` em `tests/test_adversarial_anti_self_certification.py`; `104 passed` nas suítes adversariais; `467 passed` na regressão smoke.
- **Cenários**: bilíngue PT/EN, AST (concorrência, rede, privilégio, integridade, sintaxe inválida), template×oráculo (rejeitado e aceito com evidência), `0/5` → `INSUFFICIENT_EVIDENCE`, cobertura fina bloqueada, caos executável (descritivo, AST, timeout), DTOs retrocompatíveis e 8 loops concorrentes.

## 7. Plano de Rollback & Contingência

- **Código**: `git revert` dos commits da branch antes do merge (base preservada em `216c55a`).
- **Diagnóstico em runtime**: `enable_semantic_judge=False` desliga o juiz sem reverter código.
- **Migrações / banco**: N/A (sem estado persistente além dos checkpoints locais).

## 8. Checklist de Merge

- [x] ADR-055 e plano Sprint 2 versionados
- [x] TDD RED → GREEN
- [x] Pre-Flight completo (pytest, ruff, mypy, secrets, reality audit, wiring estrito)
- [x] `state.md` e backlog atualizados (`IMP-0060` → `IMPLEMENTED`)
- [ ] Push da branch
- [ ] PR aberto / revisão
