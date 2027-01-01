# feat(coach): live coding / interview mode (IMP-0147)

**Ticket**: `IMP-0147` | **Risco**: `MEDIUM` | **Tier**: `MEDIUM`

## 1. Resumo

Adiciona modo interview-coach (CLI) que gera roteiro deterministico de live coding: esclarecer -> exemplos/bordas -> forca bruta -> otimizar -> invariantes -> testes -> implementar -> complexidade -> pitch de 90s. Inclui hints graduais (nao entrega solucao completa) e rubrica (correcao, testes, comunicacao, complexidade, seguranca). Suporta nivel junior/senior e saida markdown/json.

## 2. O que mudou

- Base: `main`
- Head: `desconhecida`
- Arquivos alterados: **0**

- _Nenhuma alteracao git detectada (repo sem base/nao-git ou `--no-git`)._

## 3. Evidencias executadas

| Item | Status | Comando | Detalhe / Evidencia |
|---|---|---|---|
| Testes automatizados (pytest) | PASS | `pytest tests/test_imp0147_interview_coach.py` | 5 passed (secoes obrigatorias, hints graduais, pitch 90s, niveis junior/senior, CLI JSON). |
| Regressao de areas afetadas | PASS | `pytest tests/test_imp0147_interview_coach.py tests/test_cli_modular_architecture.py tests/test_phase0_order_and_gate_mentor.py` | 17 passed (regressao CLI modular + fase0/gate mentor). |
| Lint (ruff check) | PASS | `ruff check .` | All checks passed. |
| Format (ruff format --check) | PASS | `ruff format <arquivos alterados>` | Arquivos formatados. |
| Tipagem estatica (mypy) | PASS | `mypy src/corporate_engineer/orchestrator/interview_coach.py src/corporate_engineer/cli/commands/interview_coach.py` | Success: no issues found in 2 source files. |
| Secret scan | NAO EXECUTADO | `python .agents/skills/corp-pipeline/scripts/secret_scanner.py .` |  |
| Wiring/reachability | PASS | `python -m corporate_engineer.cli audit --wiring` | Capability Auto-Wiring PASS. |
| Contratos de governanca | NAO EXECUTADO | `python -m corporate_engineer.cli audit --contracts` | Sera validado no pre-push strict / CI. |
| Cobertura / diff-cover | NAO EXECUTADO | `CI Combined Coverage Gate` | Validada no CI do PR. |
| CI (GitHub Actions) | NAO EXECUTADO | `gh pr checks` | Acionado apos push/PR. |

## 4. O que nao foi testado / NAO EXECUTADO

- E2E manual em sessao real de entrevista; smoke visual do markdown.

Checks sem evidencia executada (NAO EXECUTADO):
- Secret scan
- Contratos de governanca
- Cobertura / diff-cover
- CI (GitHub Actions)

## 5. Risco, Impacto e Alternativas

- **Risco**: MEDIUM (tier MEDIUM)
- **Impacto**:

Novo comando/contrato aditivo; sem mudanca em fluxos existentes. Modulo registrado no wiring/refiner/orchestrator exports.

**Alternativas consideradas:**
- Fazer coaching via prompt LLM livre: rejeitado por nao determinismo e risco de vazar solucao completa.
- Adicionar como flag no staff-brief: rejeitado para manter contrato claro e testavel.

## 6. Seguranca

Sem LLM/rede; texto deterministico. Nao expoe segredos nem executa codigo do usuario.

## 7. Rollback

Reverter o commit/PR; comando novo pode ser ignorado.

## 8. Proximos passos

- CI verde no PR (coverage gate + contracts).
- Merge e seguir para IMP-0148 (P1).

---
_corporate-engineer pr-report (IMP-0144)_

