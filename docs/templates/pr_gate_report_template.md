# {{TITULO_DO_PR}}

**Ticket**: `{{IMP-XXXX}}` | **Risco**: `{{LOW|MEDIUM|HIGH}}` | **Tier**: `{{LOW|MEDIUM|HIGH}}`

> Template canônico do relatório de PR/Gate (IMP-0144). Gere a versão determinística com:
> `python -m corporate_engineer.cli pr-report --ticket IMP-XXXX --title "..." --risk MEDIUM ... --evidence-json evidence.json -o docs/pull_requests/PR-CORP-NNN.md`
>
> Regra anti-greenwashing: só marque PASS o que foi realmente executado com evidência (comando + resultado).
> Qualquer verificação não executada permanece como **NAO EXECUTADO**.

## 1. Resumo

{{O que foi feito, em linguagem clara para revisor/gestor.}}

## 2. O que mudou

- Base: `main`
- Head: `{{branch}}`
- Arquivos alterados: {{N}}

```text
{{git diff --stat main...HEAD}}
```

**Adicionados:**
- `{{caminho}}`

**Modificados:**
- `{{caminho}}`

**Removidos:**
- `{{caminho}}`

## 3. Evidencias executadas

| Item | Status | Comando | Detalhe / Evidencia |
|---|---|---|---|
| Testes automatizados (pytest) | PASS/FAIL/NAO EXECUTADO | `pytest ...` | {{N passed / link do CI}} |
| Testes do ticket (alvo) | PASS/FAIL/NAO EXECUTADO | `pytest tests/test_impXXXX.py` | {{resultado}} |
| Lint (ruff check) | PASS/FAIL/NAO EXECUTADO | `ruff check .` | {{resultado}} |
| Format (ruff format --check) | PASS/FAIL/NAO EXECUTADO | `ruff format --check .` | {{resultado}} |
| Tipagem estatica (mypy) | PASS/FAIL/NAO EXECUTADO | `mypy .` | {{resultado}} |
| Secret scan | PASS/FAIL/NAO EXECUTADO | `secret_scanner.py .` | {{resultado}} |
| Wiring/reachability | PASS/FAIL/NAO EXECUTADO | `audit --wiring --strict` | {{resultado}} |
| Contratos de governanca | PASS/FAIL/NAO EXECUTADO | `audit --contracts` | {{resultado}} |
| Cobertura / diff-cover | PASS/FAIL/NAO EXECUTADO | `coverage report` | {{resultado}} |
| CI (GitHub Actions) | PASS/FAIL/NAO EXECUTADO | `gh pr checks` | {{link/run id}} |

## 4. O que nao foi testado / NAO EXECUTADO

- {{Area/cenario nao coberto e motivo.}}
- Checks sem evidencia executada aparecem automaticamente como NAO EXECUTADO na tabela.

## 5. Risco, Impacto e Alternativas

- **Risco**: {{LOW/MEDIUM/HIGH}} (tier {{...}})
- **Impacto**: {{quem/o que e afetado, blast radius, compatibilidade}}

**Alternativas consideradas:**
- {{Alternativa A — por que nao escolhida.}}
- {{Alternativa B — por que nao escolhida.}}

## 6. Seguranca

- {{Dados sensiveis, segredos, superfície de ataque, modo de enforcement.}}
- Ausencia de PASS no secret scan significa NAO EXECUTADO, nao aprovacao.

## 7. Rollback

{{Passos exatos para reverter (revert do PR / feature flag / remocao de arquivos). Sem migracao? Diga.}}

## 8. Proximos passos

1. {{CI verde + review}}
2. {{Merge e acompanhamento}}
3. {{Follow-up/backlog}}

---
_Template corporativo — IMP-0144. Relatorio gerado por `pr-report` quando possivel._
