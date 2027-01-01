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

## 7. Legado

1. Antes de "limpar", leia: `.agents/orchestration/improvement-backlog.md` e os ADRs do módulo.
2. Refactor preservando comportamento: testes verdes antes e depois; baseline estrutural só encolhe.
3. Migrações de API/modelo: siga o padrão de `SUPERSEDED` do `IMP-0053` -- registre o substituto, não apague a história.
