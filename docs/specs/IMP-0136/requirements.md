# IMP-0136 - Requirements (SDD)

## REQ-IMP-0136-01 - Live sem executor falha cedo (fail-closed)
Quando `run_pipeline`/`cli run` for executado em modo live (`dry_run=False`) sem executor disponivel/configurado, o sistema deve falhar cedo com mensagem acionavel, sem executar fases caras de implementacao/auditoria tardia e sem reportar `SIMULATED_NO_EXECUTOR`.

## REQ-IMP-0136-02 - Executor OpenCode injeta CodeDiff valido
Quando um executor OpenCode (ou stub compativel) estiver configurado, o pipeline live deve executar o adapter, coletar diff do workspace, converter para `CodeDiff` validado e prosseguir ate Gate 2/DELIVER conforme o fluxo normal.

## REQ-IMP-0136-03 - Dry-run preservado
`--dry-run` nao deve invocar executor real e deve manter o comportamento de simulacao existente.

## REQ-IMP-0136-04 - Validacao de escopo de path (workspace-bound)
O adapter/pipeline deve rejeitar mudancas com path absoluto, traversal (`..`) ou fora do workspace/symlink escape (fail-closed).

## REQ-IMP-0136-05 - Segredo bloqueia resultado
Se segredo for detectado no diff/arquivos alterados/logs capturados do executor, o resultado deve ser bloqueado (fail-closed) com erro acionavel.

## REQ-IMP-0136-06 - Timeout fail-closed
Timeout ou exit code nao-zero do executor deve resultar em falha fail-closed com diagnostico acionavel (sem retry interno do executor).
