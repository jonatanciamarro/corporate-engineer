# RUNBOOK Operacional -- corporate-engineer

> Casos reais vividos neste repositório, com passos acionáveis. Deriva da Seção 7 da
> [análise do Guia E2E](plans/ANALYSIS-E2E-GUIDE-CORPORATE-REALITY.md) (`IMP-0105`).

## 1. Ambiente quebrado (`.venv` órfã / guard fail-closed)

**Sintoma**: `shell`/`write`/`edit` bloqueados com `Fail-closed PreToolUse guard`; `pytest` não roda.

1. Diagnóstico: `.venv\Scripts\python --version` -- se falhar, a base sumiu.
2. Restaure a base: `uv python install 3.11.9` (mesmo caminho do `pyvenv.cfg` preserva a `.venv`).
3. Reinstale deps: `uv pip install -e ".[dev,onnx]" ruff mypy`.
4. Verifique: `doctor` deve ficar HEALTHY 5/5; hook de guard deve responder `allow`.
5. Registre a recuperação no `state.md` (changelog) -- recuperações em 2026-12-15/19/21 são o histórico.

**Nunca** use `CORP_HOOK_FAIL_OPEN=1` como atalho permanente: é escape hatch documentado, não conserto.

## 2. `index.lock` / git travado após crash

1. Confirme que não há processo git vivo: `Get-Process git`.
2. Remova o lock órfão: `Remove-Item .git/index.lock` (só depois do passo 1).
3. Refaça a operação; nunca apague o `.git` do repo.

## 3. Pre-push reprovado

1. Leia o motivo: o audit --strict agora imprime as linhas FAILED/ERROR do pytest (IMP-0086).
2. Teste isolado de PATH: rode o teste com .venv\Scripts no PATH -- se passar so assim, e dependencia de ambiente (IMP-0085/IMP-0090).
3. Memoria do sandbox: CORP_PREPUSH_WORKERS=2 reduz os workers (IMP-0087).
4. Modo fast opcional (opt-in, IMP-0134): CORP_PREPUSH_MODE=fast roda secret scan + audit --contracts + audit --wiring --strict + test-surgical --base-branch ${CORP_PREPUSH_BASE_BRANCH:-main} (blast radius do diff). **Default permanece strict** (smoke completo) e **a CI continua strict obrigatoria** -- o modo fast e apenas feedback local mais rapido, nao substitui o gate real.
5. Ratchet estrutural: pytest tests/test_structural_budget.py -q mostra o simbolo que cresceu -- extraia codigo em vez de subir o baseline.
6. Reachability: modulo CLI-only deve ser declarado OFFLINE_TOOL com justificativa ou exposto no loop vivo.
7. Piso de cobertura (ratchet, IMP-0108): hoje **87%** (baseline medido em 2026-12-22 no job combinado do CI). O piso **só sobe** -- codigo novo sem teste derruba o coverage-gate e precisa vir com testes, nao com rebaixamento do piso.

## 4. Ticket ruim (pedido vago)

1. Recuse rodar às cegas: reformule o pedido em objetivo verificável (o que muda, onde, como saber que funcionou).
2. Procure o dono do contexto: `state.md` (onda ativa), backlog (`IMP-XXXX`), ADRs recentes.
3. Se a decisão for do usuário, pergunte -- custa menos que implementar errado.

## 5. Review política

1. Separe fato de opinião: evidência (testes, logs, ADR) antes de argumento.
2. Mudança de baseline/ratchet ou de semântica viva: exige ADR e aprovação explícita.
3. Não force merge com check vermelho; registre a decisão (WARN vs BLOCK) no PR.

## 6. On-call / incidente

1. Contenha: pare o trabalho em curso (`git status` para ver o que está sujo); nada de commits por impulso.
2. Colete: logs do hook/audit, saída do `doctor`, `sysinit`.
3. Decida rollback (`git revert <merge>` num PR novo) vs hotfix -- prefira revert quando o blast radius é incerto.
4. Pós-incidente: registre no `state.md` e no backlog (`IMP-XXXX`) a causa e a trava que evita recorrência.

## 7. Política de dados sensíveis e safe-mode (IMP-0145)

Classificação de todo texto inspecionado (logs, prompts, payloads de ferramentas):

| Classe | Significado | Comportamento |
|---|---|---|
| `PUBLIC` | Sem segredo nem PII | Segue normalmente |
| `INTERNAL` | PII (e-mail, CPF) | Mascarado em logs/prompts; nunca persistir em claro |
| `SECRET` | Credencial/token/chave (scanner canônico) | Mascarado sempre; bloqueio de escrita/envio pelo guard |

1. Redação automática: `RedactingLogFilter` (`quality/data_governance.py`) está ligado ao
   logger de telemetria/fallback, e `redact_text`/`classify_text` são reutilizáveis em novos
   sinks. Logs nunca devem conter segredo em claro -- há teste travando isso.
2. CLI de apoio: `python -m corporate_engineer.cli data-governance --action scan|redact|check-action`.
   `scan` com segredo retorna exit 3; `check-action` bloqueado retorna exit 3 com JSON da decisão.
3. Safe-mode para ações destrutivas (delete, banco, migração reversa, infra/prod):
   `advisory` apenas avisa; `confirm` (padrão) exige confirmação humana explícita;
   `strict` bloqueia independentemente. Resolução: env `CORP_SAFE_MODE` >
   `.corp/config.json` (`safe_mode`) > `confirm`. Valor de env inválido volta para `confirm`
   (fail-closed para o padrão, nunca para o modo mais permissivo).
4. Ajuste consciente em repo novo: `corp init` já gera `safe_mode: confirm` e
   `data_policy` (`redact_logs`, `block_secrets`, confirmação para destrutivas) no
   `.corp/config.json`. Só relaxe com ticket explícito e registro no PR.

## 8. Legado

1. Antes de "limpar", leia: `.agents/orchestration/improvement-backlog.md` e os ADRs do módulo.
2. Refactor preservando comportamento: testes verdes antes e depois; baseline estrutural só encolhe.
3. Migrações de API/modelo: siga o padrão de `SUPERSEDED` do `IMP-0053` -- registre o substituto, não apague a história.
