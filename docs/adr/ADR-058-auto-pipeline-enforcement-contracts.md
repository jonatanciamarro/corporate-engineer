# ADR-058: Auto-Pipeline Enforcement — Contratos Executáveis para Fases, Gates e Registros (`IMP-0065`)

- **Status**: Aceito (Gate 1 aprovado em 2026-12-10)
- **Data**: 2026-12-10
- **Ticket / Melhoria**: `IMP-0065` (Sprint 5, pós-`IMP-0062`)
- **Autores**: Corp-Pipeline Master Orchestrator

---

## 1. Contexto & Drivers de Decisão

O protocolo Corp-Pipeline (`Fase 0 -> 1 -> 1.5 -> 1.6 -> 1.7 -> Gate 1 -> TDD -> Pre-Flight -> Gate 2 -> PR`) vive em prosa (skills, regras e `AGENTS.md`). O agente executa o que lembra no contexto, e o harness só audita uma fração. Evidências desta sessão:

1. A entrevista `grill-me_v2` foi pulada na Sprint 3 sem que nada bloqueasse.
2. Um commit caiu na branch de outra sessão (`fix/phase0-doctor-risk-ci`) por falta de contrato de branch.
3. Dois ADRs receberam o número `053` (colisão de numeração).
4. `integration-registry.md` afirmava um `StdioMCPClient` que não existia.
5. `state.md` ficou defasado entre branches em vários momentos.

O `PhaseContractAuditor` (`ADR-054`) audita a ordem de fases depois do fato, mas não impede a ação nem valida artefatos de governança. A automação precisa ser um contrato executável, não memória do modelo.

---

## 2. Requisitos Alinhados (`grill-me_v2`, 2026-12-10)

1. **Módulo central**: `quality/contract_enforcer.py` com regras declarativas, exposto por `audit --contracts` e consumido pelos hooks `pre-commit`, `commit-msg` e `Stop` (fonte única, sem lógica duplicada).
2. **Reachability de `.agents`**: órfãos legados entram em allowlist versionada com justificativa (mesmo padrão do `OFFLINE_TOOL` do reachability de módulos); itens novos ou declarados wired não podem ser órfãos.
3. **Frescor do `state.md`**: o `Stop` bloqueia divergência de branch; métricas antigas ou working tree sujo geram aviso; o turnover obrigatório é exigido no Gate 2/PR antes da entrega.

O escopo está fechado pelo ticket e pelas respostas; a entrevista encerra aqui.

---

## 3. Opções Consideradas & Decisão

| Opção | Prós | Contras | Decisão |
|---|---|---|---|
| **A (Escolhida)**: `ContractEnforcer` central + `audit --contracts` + hooks locais + allowlist versionada | Regras em um só lugar, testável, auditável offline e com bloqueio no ponto mais barato | Nova superfície em `quality/` e necessidade de instalar os hooks | **Aceita** |
| **B**: lógica espalhada em cada hook | Menos arquivos | Regras duplicadas, difíceis de testar e divergentes | Rejeitada |
| **C**: só CI | Nenhum hook local | Detecta tarde (após push) e não bloqueia no `Stop` | Rejeitada |

---

## 4. Decisão & Contratos

```python
class ContractSeverity(str, Enum):
    BLOCK = "BLOCK"
    WARN = "WARN"


class ContractViolation(_FrozenDTO):
    contract_id: str
    severity: ContractSeverity
    detail: str
    remediation: str = ""


class ContractAuditReport(_FrozenDTO):
    workspace_root: str
    passed: bool
    violations: list[ContractViolation]
    checked_contracts: list[str]
    duration_ms: float
    timestamp: str
```

`ContractEnforcer(workspace_root, base_branch="main", allowlist_path=None)` com regras:

1. **`branch-discipline`** (`BLOCK`): não commitar em `main`/`master`; branch deve casar `^(feat|fix|docs|perf|refactor|test|chore)/[a-z0-9._-]+$`.
2. **`conventional-commit`** (`BLOCK`): assunto do commit casa `^(feat|fix|refactor|perf|test|docs|chore)(\(.+\))?: .+`.
3. **`pr-document`** (`BLOCK` no push/Gate 2): branch à frente da base exige `docs/pull_requests/PR-CORP-*.md` alterado no intervalo `merge-base..HEAD`.
4. **`state-sync`** (`BLOCK`/`WARN`): branch do `state.md` == HEAD (`BLOCK`); métricas mais antigas que o último commit ou working tree sujo (`WARN`).
5. **`adr-integrity`** (`BLOCK`/`WARN`): numeração única; título `ADR-NNN`, `**Status**`, seção de decisão e de consequências; `Proposto` com ticket `IMPLEMENTED` no backlog → `BLOCK`; seções ausentes → `WARN`.
6. **`registry-truth`** (`BLOCK`): classes/caminhos citados em `integration-registry.md` existem de fato (AST) no arquivo declarado.
7. **`agents-reachability`** (`BLOCK`/allowlist): skill `DAILY`, subagente e comando referenciados por workflow/hook/CLI/registry; allowlist versionada em `.agents/orchestration/reachability-allowlist.json`.

Integração: `audit --contracts [--contracts-scope commit|push|stop|all]`; `git_hooks_installer.py` gera `pre-commit` e `commit-msg`; `session_turnover_gate.py` consome `state-sync` e bloqueia divergência de branch.

---

## 5. Consequências, Blast Radius & Rollback

- **Positivas**: o protocolo passa a ser verificado no ponto mais barato (commit/push/Stop), com evidência offline e sem depender do modelo lembrar.
- **Negativas / Riscos**: hooks mais lentos (git + AST, sub-segundo); falso bloqueio em campos de ADR legados (mitigado por `WARN` e allowlist). Commit em `main` passa a ser impossível por acidente.
- **Blast Radius**: `quality/contract_enforcer.py` (novo), `quality/git_hooks_installer.py`, `cli/commands/quality.py`, `cli/parser.py`, `mcp/server.py`, `models.py`, `.agents/orchestration/hooks/session_turnover_gate.py`, `.agents/orchestration/reachability-allowlist.json`, `tests/`.
- **Rollback**: `git revert` dos commits da branch `feat/IMP-0065-auto-pipeline-enforcement`; remover os hooks instalados restaura o fluxo anterior sem tocar no código.

---

## 6. Follow-ups

- Corrigir o conteúdo genérico do `StaffMentorEngine` (repetição observada pelo usuário).
- Estender o contrato de ADR para exigir evidência de Gate no próprio documento.

## 7. Referências

- `docs/plans/PLAN-ANTI-THEATER-SPRINTS.md`, `.agents/orchestration/improvement-backlog.md` (`IMP-0065`)
- `ADR-044` (reachability), `ADR-054` (phase contract), `ADR-057` (gates honestos)
