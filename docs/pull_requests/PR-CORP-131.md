# feat(mentor): template 3 camadas no staff-brief (IMP-0146)

**Ticket**: `IMP-0146` | **Risco**: `MEDIUM` | **Tier**: `MEDIUM`

## 1. Resumo

Adiciona mentor_layers.py com formato unico Simples (1 min) / Pratico (faca isso) / Detalhado (por que/trade-off) para contexto gate/review/error, com bloco de Risco/Impacto/Alternativa/Rollback. staff-brief ganha --brief/--detailed e campos de impacto/alternativa/rollback; saida padrao permanece inalterada sem as flags.

## 2. O que mudou

- Base: `main`
- Head: `desconhecida`
- Arquivos alterados: **0**

- _Nenhuma alteracao git detectada (repo sem base/nao-git ou `--no-git`)._

## 3. Evidencias executadas

| Item | Status | Comando | Detalhe / Evidencia |
|---|---|---|---|
| Testes automatizados (pytest) | PASS | `pytest tests/test_imp0146_mentor_layers.py` | 11 passed (snapshot brief, modos, contextos gate/review/error, guidance via report real, CLI --brief/--detailed). |
| Regressao de areas afetadas | PASS | `pytest test_imp0146 + test_staff_mentor_engine + test_mentor_contextual_content + test_phase0_order_and_gate_mentor + test_cli_modular_architecture` | 37 passed na regressao de mentor/CLI; 14 passed no recorte de arquitetura CLI. |
| Lint (ruff check) | PASS | `ruff check .` | All checks passed. |
| Format (ruff format --check) | PASS | `ruff format --check <arquivos alterados>` | Arquivos formatados. |
| Tipagem estatica (mypy) | PASS | `mypy mentor_layers.py staff_brief.py orchestrator.py` | Success: no issues found in 3 source files. |
| Secret scan | PASS | `audit --contracts (inclui secret scan)` | Pre-Flight Secret Scan PASS. |
| Wiring/reachability | PASS | `python -m corporate_engineer.cli audit --wiring` | Capability Auto-Wiring PASS. |
| Contratos de governanca | PASS | `python -m corporate_engineer.cli audit --contracts` | Contract Audit PASS. |
| Cobertura / diff-cover | NAO EXECUTADO | `CI Combined Coverage Gate` | Validada no CI do PR. |
| CI (GitHub Actions) | NAO EXECUTADO | `gh pr checks` | Acionado apos push/PR. |

## 4. O que nao foi testado / NAO EXECUTADO

- Integracao visual no hook/UX fora do CLI; o template e consumivel por gate/review/error via CLI.

Checks sem evidencia executada (NAO EXECUTADO):
- Cobertura / diff-cover
- CI (GitHub Actions)

## 5. Risco, Impacto e Alternativas

- **Risco**: MEDIUM (tier MEDIUM)
- **Impacto**:

Novo renderer aditivo e novo comando CLI apenas estendido por flags opcionais. Nenhum fluxo existente muda sem opt-in; orcamento estrutural preservado ao extrair staff-brief para modulo dedicado.

**Alternativas consideradas:**
- Reescrever format_markdown do StaffMentorEngine: rejeitado para nao alterar saida padrao existente.
- Gerar texto via LLM: rejeitado por nao determinismo e risco de greenwashing.

## 6. Seguranca

Sem dados sensiveis; texto e deterministico a partir do brief/evidencia ja existentes.

## 7. Rollback

Reverter o commit/PR. Sem migracao; flags novas podem ser ignoradas.

## 8. Proximos passos

- CI verde no PR (coverage gate).
- Merge e seguir para IMP-0147 (P1).

---
_corporate-engineer pr-report (IMP-0144)_

