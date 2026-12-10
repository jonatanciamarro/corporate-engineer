# Plano Técnico (`plan_v2`) — `IMP-0065`: Auto-Pipeline Enforcement (Contratos Executáveis)

- **ADR Base**: [ADR-058-auto-pipeline-enforcement-contracts.md](../adr/ADR-058-auto-pipeline-enforcement-contracts.md)
- **Branch**: `feat/IMP-0065-auto-pipeline-enforcement`
- **Risco**: `HIGH` (hooks de commit/push/Stop e governança de registros)

---

## 1. Declaração do Problema & KPIs de Sucesso

O protocolo depende da memória do agente. Nesta sessão isso já gerou entrevista pulada, commit em branch alheia, ADR duplicado, registro mentindo e `state.md` defasado. O objetivo é transformar essas regras em contratos verificáveis no ponto mais barato.

**KPIs de Aceitação**:
- Commit em `main`/`master` bloqueado em **100%** dos casos.
- Assunto de commit fora do padrão Conventional Commits bloqueado.
- Branch à frente da base sem `PR-CORP-*.md` alterado bloqueia no push.
- `Stop` bloqueia quando a branch do `state.md` divergir do HEAD; defasagem de métricas gera aviso.
- `audit --docs`: numeração duplicada de ADR falha; `Proposto` com ticket `IMPLEMENTED` falha.
- `registry-truth`: classe/caminho inexistente no registro falha (o caso `StdioMCPClient` teria falhado).
- `agents-reachability`: órfão novo falha; legado só passa via allowlist versionada justificada.
- Suíte completa, Ruff, Mypy, secrets e wiring estrito com **0 erros**.

---

## 2. Matriz de Trade-offs

| Critério | Opção A (Recomendada): módulo central + hooks | Opção B: regras por hook | Opção C: só CI |
|---|---|---|---|
| **Arquitetura** | `ContractEnforcer` declarativo + `audit --contracts` | Lógica replicada | Workflow único |
| **Latência** | Sub-segundo (git + AST) no commit/Stop | Igual | Nenhuma local |
| **Custo / Dependências** | Zero novas | Zero | Zero |
| **Complexidade** | Média | Média-alta (duplicação) | Baixa |
| **Tolerância a Falhas** | Alta (allowlist + severidade) | Média | Baixa (late detection) |
| **Garantia real** | Alta (bloqueia antes do push) | Média | Média-baixa |

---

## 3. Contratos Formais & DTOs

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

`ContractEnforcer.audit(scope: str = "all") -> ContractAuditReport`, com regras `branch-discipline`, `conventional-commit`, `pr-document`, `state-sync`, `adr-integrity`, `registry-truth` e `agents-reachability`.

---

## 4. Modelagem de Ameaças (STRIDE) & Chaos Matrix

| Eixo | Risco | Invariante | Cenário TDD |
|---|---|---|---|
| **Spoofing** | Allowlist usada para esconder órfãos novos | Entrada exige `id` + `reason` e item novo falha | `test_allowlist_requires_reason_and_does_not_cover_new_items` |
| **Tampering** | Registro editado para "provar" classe inexistente | Registro validado contra AST real | `test_registry_truth_detects_missing_class` |
| **Repudiation** | Violação sem rastro | Relatório com `contract_id`, severidade e remediação | `test_audit_report_lists_all_violations` |
| **Information Disclosure** | Mensagem de commit vaza segredo | Contrato reusa o secret scanner antes de reportar | `test_commit_contract_rejects_secret_message` |
| **Denial of Service** | Git travado no hook | Subprocessos com timeout e falha fechada | `test_git_helpers_timeout_fail_closed` |
| **Elevation of Privilege** | Commit direto na main | Regra dura de branch | `test_branch_discipline_blocks_main` |

**Chaos Matrix**: repositório git temporário com branch `main`, branch válida, ADR duplicado, registro falso, skill órfã e allowlist inválida; cenário concorrente de dois audits sob `RLock`.

---

## 5. Rollback & Blast Radius

- **Blast Radius**: `quality/contract_enforcer.py` (novo), `quality/git_hooks_installer.py`, `cli/commands/quality.py`, `cli/parser.py`, `mcp/server.py`, `models.py`, `.agents/orchestration/hooks/session_turnover_gate.py`, `.agents/orchestration/reachability-allowlist.json`, `tests/`.
- **Rollback**: `git revert` dos commits da branch; remover os hooks instalados (`pre-commit`, `commit-msg`) restaura o fluxo anterior sem tocar no código.
- **Compatibilidade**: `audit --contracts` é flag nova; o `Stop` mantém avisos existentes e adiciona bloqueio apenas na divergência de branch.

---

## 6. Roteiro Cirúrgico

1. **Contratos** (`models.py`): `ContractSeverity`, `ContractViolation`, `ContractAuditReport`; exports.
2. **Motor** (`quality/contract_enforcer.py`): helpers git (`subprocess` com timeout, `shell=False`), 7 regras, allowlist e relatório sob `RLock`.
3. **CLI/MCP**: `audit --contracts [--contracts-scope]`; tool MCP read-only `contracts_audit`; domínio no `ContextAwarePromptRefiner`.
4. **Hooks**: `git_hooks_installer.py` gera `pre-commit` (branch + ADR/docs leves) e `commit-msg` (Conventional Commits); `session_turnover_gate.py` bloqueia divergência de branch.
5. **Allowlist**: `.agents/orchestration/reachability-allowlist.json` inicial com justificativa para legado.
6. **TDD**: `tests/test_contract_enforcer_auto_pipeline.py` cobrindo cada regra, allowlist, timeout, concorrência e integração CLI/MCP/hooks.

---

## 7. Síntese Pedagógica (`staff-mentor`)

- **Analogia**: regras de trânsito que ninguém fiscaliza viram sugestão; o `ContractEnforcer` é o radar com multa automática no pontinho mais barato (commit), não só no destino (CI).
- **Deep-dive**: quanto mais cedo o contrato falha, menor o custo de correção e menor o blast radius; allowlist com justificativa impede que a dívida legada esconda regressões novas.
- **STAR**: Situação: protocolo em prosa e falhas silenciosas de governança. Ação: contratos declarativos + hooks + audit + allowlist. Resultado: garantia automática, offline e testável.
