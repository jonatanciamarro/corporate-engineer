# PR-CORP-064 -- feat(adversarial): IMP-0066 -- Dialética Orientada a Evidência (ADR-059)

> **Branch**: `feat/IMP-0066-evidence-driven-dialectic`
> **Base**: `main` (`a6f0296`, pós-merge `PR #73`; governança do `PR #74` já na base via merge subsequente)
> **ADR**: `docs/adr/ADR-059-evidence-driven-dialectic.md`
> **Plano**: `docs/plans/PLAN-IMP-0066-evidence-driven-dialectic.md`
> **Data**: `2026-12-10`
> **Pre-Flight**: `APPROVED (smoke 525 passed / 223 slow deselected | full 748 passed | Ruff 0 [294] | Mypy 0 [155] | Secrets 0 | audit --reality PASS | audit --wiring --strict PASS)`

## 1. Identificação da Demanda

| Campo | Valor |
|---|---|
| ID | `IMP-0066` |
| Categoria | `SECURITY` / `RELIABILITY` / `ORCHESTRATION` |
| Título | Dialética Orientada a Evidência |
| ADR | `ADR-059` |
| Branch | `feat/IMP-0066-evidence-driven-dialectic` |
| Risco | `HIGH` (oráculo de segurança e veredito de bloqueio) |

## 2. Pre-Flight Final

| Check | Resultado | Detalhe |
|---|---|---|
| Smoke (`pytest -m "not slow"`) | PASS | `525 passed, 223 deselected in 86.96s` |
| Suíte completa (`pytest`) | PASS | `748 passed in 245.83s` |
| Ruff check / format | PASS | `All checks passed!` / `294 files already formatted` |
| Mypy | PASS | `0 issues` em `155` arquivos |
| Secret Scanner | PASS | `0 secrets` |
| Reality Audit | PASS | `6 REAL_ENFORCED` + `1 DETERMINISTIC_PROXY` |
| Wiring / Reachability | PASS | `audit --wiring --strict --test-marker "not slow"` PASS |

## 3. Resumo das Mudanças

1. **`ProbeRunner` (`adversarial.py`)**: executa probes estruturais confinados ao workspace; regras AST por categoria; retorna `RED` (risco reproduzido), `GREEN` (controle comprovado) ou `ERROR` (alvo inválido/fora do workspace/sintaxe) — nunca `GREEN` em erro.
2. **Probes no hardening**: `ArchitectureTranscender.transcend(..., target_files=...)` gera um `HardeningProbe` por vulnerabilidade e o executa; sem alvo o probe fica `SKIPPED` e não certifica.
3. **Cadeia de evidência**: `EvidenceRecord` tipada (`HEURISTIC`/`AST`/`TEST_RESULT`/`GIT`/`HUMAN`) com digest SHA-256, anexada ao `RedTeamAttackReport`.
4. **Curto-circuito**: a rodada 2 do loop só roda se o digest de evidência mudar; sem novidade, encerra em `HARDEN_REQUIRED`.
5. **Juiz NLI como filtro**: só rebaixa falso positivo heurístico; evidência AST nunca é rebaixada e o juiz nunca eleva para `VERIFIED`.
6. **Grafo**: após `IMPLEMENT`, re-executa os probes e exige `GREEN` antes do Gate 2 (`_probes_all_green`), registrando `hardening_probes` no relatório.
7. **6 Elos**: `ProbeRunner` exportado em `orchestrator/__init__.py` e no topo; CLI `--target-file`; MCP `target_files`; testes de wiring.

## 4. Contratos (retrocompatíveis)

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
    probe_target: str = ""
    outcome: ProbeOutcome = ProbeOutcome.SKIPPED
    detail: str = ""
```

Extensões: `RedTeamAttackReport.evidence_chain`, `TranscendenceHardening.probe`, `AdversarialVerdict.evidence_digest`.

## 5. Evidências de Teste (Fases 2 & 3 - Shift-Left TDD)

- [x] **RED**: `ImportError` dos novos DTOs/módulos antes da implementação.
- [x] **GREEN**: `16 passed` em `tests/test_evidence_driven_dialectic.py`; `63 passed` nas suítes adversariais; `525 passed` no smoke; `748 passed` na suíte completa.
- **Cenários**: cadeia tipada, digest determinístico, probe RED/GREEN por categoria, path confinement, sintaxe inválida → ERROR, probes a partir de `target_files`, `SKIPPED` sem alvo, RED aceito como pendente e probe ausente rejeitado, curto-circuito da rodada 2, juiz sem rebaixar AST, `_probes_all_green` no grafo, concorrência (8 threads), DTOs e wiring CLI/MCP.

## 6. Plano de Rollback & Contingência

- **Código**: `git revert` do commit `1a5bf9b` antes do merge; base preservada.
- **Runtime**: `enable_semantic_judge=False` desliga apenas o juiz NLI; `target_files` omitido mantém probes `SKIPPED` (sem certificação).
- **Migrações / banco**: N/A.

## 7. Checklist de Merge

- [x] ADR-059 e plano versionados
- [x] TDD RED → GREEN
- [x] Pre-Flight completo (smoke, full, ruff, mypy, secrets, reality, wiring estrito)
- [x] `state.md` e backlog atualizados
- [x] 10 itens promovidos a `VERIFIED` no mesmo branch
- [ ] Push da branch
- [ ] PR aberto / revisão
