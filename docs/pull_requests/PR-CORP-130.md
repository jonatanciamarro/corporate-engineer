# feat(security): classificacao de dados, redacao em logs e safe-mode (IMP-0145)

**Ticket**: `IMP-0145` | **Risco**: `MEDIUM` | **Tier**: `MEDIUM`

## 1. Resumo

Adiciona quality/data_governance.py: classificacao PUBLIC/INTERNAL/SECRET reutilizando o scanner canonico, redacao de segredo e PII (e-mail/CPF), RedactingLogFilter ligado ao logger de fallback da telemetria e safe-mode (advisory/confirm/strict) para acoes destrutivas. CLI data-governance (scan/redact/check-action). init emite safe_mode e data_policy; politica documentada no RUNBOOK secao 7.

## 2. O que mudou

- Base: `main`
- Head: `feat/IMP-0145-data-safe-mode`
- Arquivos alterados: **13**

```text
.env.example                                       |   1 +
 docs/RUNBOOK.md                                    |  26 +-
 .../cli/commands/data_governance.py                | 104 +++++++
 src/corporate_engineer/cli/main.py                 |   2 +
 src/corporate_engineer/cli/parser.py               |   2 +
 src/corporate_engineer/prompt/refiner.py           |  11 +
 src/corporate_engineer/quality/__init__.py         |  16 ++
 src/corporate_engineer/quality/data_governance.py  | 300 +++++++++++++++++++++
 src/corporate_engineer/quality/init_bootstrap.py   |   7 +
 src/corporate_engineer/quality/wiring_auditor.py   |   3 +
 src/corporate_engineer/telemetry/fallback.py       |  10 +
 state.md                                           |   7 +-
 tests/test_imp0145_data_governance.py              | 219 +++++++++++++++
 13 files changed, 704 insertions(+), 4 deletions(-)
```

**Adicionados:**
- `src/corporate_engineer/cli/commands/data_governance.py`
- `src/corporate_engineer/quality/data_governance.py`
- `tests/test_imp0145_data_governance.py`

**Modificados:**
- `.env.example`
- `docs/RUNBOOK.md`
- `src/corporate_engineer/cli/main.py`
- `src/corporate_engineer/cli/parser.py`
- `src/corporate_engineer/prompt/refiner.py`
- `src/corporate_engineer/quality/__init__.py`
- `src/corporate_engineer/quality/init_bootstrap.py`
- `src/corporate_engineer/quality/wiring_auditor.py`
- `src/corporate_engineer/telemetry/fallback.py`
- `state.md`

## 3. Evidencias executadas

| Item | Status | Comando | Detalhe / Evidencia |
|---|---|---|---|
| Testes automatizados (pytest) | PASS | `pytest tests/test_imp0145_data_governance.py` | 22 passed (classificacao, redacao, filtro de log, safe-mode, CLI, bootstrap, RUNBOOK). |
| Regressao de areas afetadas | PASS | `pytest IMP-0142/0143/0144/0145 + security/hooks/cli modular` | 95 passed em 40.43s; hermeticidade + registry docs: 29 passed no recorte inicial. |
| Lint (ruff check) | PASS | `ruff check . (apos --fix de imports)` | All checks passed. |
| Format (ruff format --check) | PASS | `ruff format --check <arquivos alterados>` | Arquivos formatados. |
| Tipagem estatica (mypy) | PASS | `mypy data_governance.py data_governance(cmd).py fallback.py init_bootstrap.py` | Success: no issues found in 4 source files. |
| Secret scan | PASS | `audit --wiring/--contracts (inclui secret scan)` | Pre-Flight Secret Scan PASS: zero segredos. |
| Wiring/reachability | PASS | `python -m corporate_engineer.cli audit --wiring` | Capability Auto-Wiring PASS. |
| Contratos de governanca | PASS | `python -m corporate_engineer.cli audit --contracts` | Contract Audit PASS. |
| Cobertura / diff-cover | NAO EXECUTADO | `CI Combined Coverage Gate` | Validada no CI do PR; testes cobrem classificador, filtro, safe-mode e CLI. |
| CI (GitHub Actions) | NAO EXECUTADO | `gh pr checks` | Acionado apos push/PR. |

## 4. O que nao foi testado / NAO EXECUTADO

- Cobertura de PII alem de e-mail/CPF (ex.: telefone, documentos internacionais) fica para follow-up; padroes sao extensives em um unico modulo.

Checks sem evidencia executada (NAO EXECUTADO):
- Cobertura / diff-cover
- CI (GitHub Actions)

## 5. Risco, Impacto e Alternativas

- **Risco**: MEDIUM (tier MEDIUM)
- **Impacto**:

Modulo novo aditivo + CLI nova + filtro no logger de fallback. Default safe preservado (confirm; env invalido volta para confirm). Sem execucao automatica de comandos inspecionados.

**Alternativas consideradas:**
- Reusar redatores pontuais existentes (swarm/lora): rejeitado por duplicar padroes e nao cobrir logs nem safe-mode de forma uniforme.
- Bloquear sempre (strict global) em vez de confirm: rejeitado por excesso de bloqueio em repos legados adotando a ferramenta.

## 6. Seguranca

Segredo/PII nunca retornam em claro: classify/redact mascaram, filtro de log reescreve a mensagem renderizada, scan de segredo retorna exit 3. Acoes destrutivas exigem confirmacao no modo padrao.

## 7. Rollback

Reverter o commit/PR. Nenhuma migracao; .corp/config.json gerado pode ser removido do repo alvo.

## 8. Proximos passos

- CI verde no PR (coverage gate).
- Merge e seguir para IMP-0146 (mentor 3 camadas).

---
_corporate-engineer pr-report (IMP-0144)_

