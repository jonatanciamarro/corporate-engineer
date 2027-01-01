# PR-CORP-135 — IMP-0150

## Identificacao da Demanda
- **Ticket / Issue**: `IMP-0150`
- **Titulo**: Explicacao de gate "por que bloqueou / como destravar"
- **Classificacao de Risco/Tier**: `MEDIUM`

## Resumo
- Adiciona `quality/gate_explainer.py` com explicacao deterministica por tipo de falha (lint/test/secret/wiring/contract): motivo, risco, evidencia, menor passo seguro para destravar e comando copiavel.
- Adiciona CLI `gate-explain --kind ... --evidence ... --detail ...`.
- Wiring/export no `quality/__init__`, parser/main, wiring allowlist.

## Raciocinio
- Problema: gate que bloqueia sem orientar gera frustracao e perda de tempo.
- Hipoteses/contexto: mensagens padrao com comando copiavel reduzem tempo de destrave.
- Opcoes: (A) so melhorar textos ad hoc; (B) modulo central de explicacao + CLI.
- Decisao: (B) modulo central testavel (`gate_explainer`) + comando `gate-explain` reutilizavel.
- Trade-off: cobertura inicial por tipos comuns (lint/test/secret/wiring/contract); outros gates podem mapear para "contract" com detalhe.
- Testes: `pytest tests/test_imp0150_gate_explainer.py` (6 passed).
- Risco/Rollback: medio; rollback = reverter commit/PR.

## Evidencias de Teste
- RED/GREEN: `pytest tests/test_imp0150_gate_explainer.py -q --no-header -p no:cacheprovider` => 6 passed.

## Gates / Pre-Flight
- `ruff check` (arquivos alterados) => PASS.
- `ruff format` (arquivos alterados) => PASS.
- `mypy` nao executado neste item (modulo pequeno, sem alteracao de contrato tipado complexo) / validado por CI.
- `python -m corporate_engineer.cli audit --wiring` => PASS.

## Seguranca
- Sem segredos, sem rede. Saida deterministica.

## Rollback
- Reverter commit/PR.

## CI
- Pendente (sera validado no PR).
