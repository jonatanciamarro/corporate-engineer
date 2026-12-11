# ADR-061: Orçamento Estrutural & Decomposição de God Files (`IMP-0069`–`IMP-0073`)

- **Status**: Aceito (Gate 1 aprovado em 2026-12-11; `IMP-0069` em implementação)
- **Data**: 2026-12-10
- **Ticket / Melhoria**: `IMP-0069`–`IMP-0073` (backlog, origem na auditoria estrutural read-only da sessão de 2026-12-10)
- **Autores**: Corp-Pipeline Master Orchestrator (análise via skill `o-que-voce-faria`)

---

## 1. Contexto & Evidência

Auditoria estática (AST) de `src/` e `tests/` mediu **152 arquivos Python** e **~46.9k LOC** no repositório. O `pyproject.toml` não define nenhum teto de complexidade, tamanho de função ou número de métodos, então nada impede a concentração crescente de responsabilidades.

Medições reais (2026-12-10):

| Arquivo | LOC | Maior classe (LOC / métodos) | Maior função | Fan-in / imports internos |
|---|---|---|---|---|
| `orchestrator/graph.py` | 1447 | `AutonomousEngineeringGraph` 1324 / **31** | **`run_pipeline` 557 LOC** | 5 / 14 |
| `mcp/server.py` | 1299 | `CorporateEngineerMCPServer` 826 / **43** | — | 5 / **27** |
| `models.py` | 1492 | 117 DTOs `_FrozenDTO` flat | — | **48** / 0 |
| `orchestrator/adversarial.py` | 1672 | `AdversarialRedTeam` 508 / 15 | `attack` 129 | 6 / 2 |
| `system_one/nli_engine.py` | 989 | `ONNXNLIDecisionEngine` 821 / **28** | `evaluate` 113 | 8 / 4 |
| `orchestrator/sysinit.py` | 808 | `UniversalSysInitEngine` 521 / 12 | — | 4 / 8 |
| `cli/commands/orchestrator.py` | 735 | 12 funções (26–96 LOC) | `handle_swarm` 96 | 3 / 8 |
| `mcp/client.py` | 697 | 3 transportes no mesmo arquivo | — | 3 / 2 |
| `quality/wiring_auditor.py` | 652 | `CapabilityWiringAuditor` 378 / 12 | `run` (classe) 231 | 6 / 1 |

Outros god functions em `src/`: `handle_decide` 209, `_anticipate_impl` 200, `_build_causal_notebook_cells` 189, `_run_in_environment` 176, `refine` 161, `run` (benchmark) 155, `_build_aggregated_report` 147, `__init__` (heuristic) 139.

Em `tests/`: `test_gemini_lora_pipeline.py` 710, `test_imp0031_adversarial_reverification.py` 703, `test_mcp_server_and_plugin.py` 672, `test_runtime_honesty_and_wiring.py` 635.

**Concentração**: ~13% do código Python vive em 4 arquivos ≥1000 LOC; ~39% em arquivos ≥500 LOC.

**Classificação**: `graph.py` (god object + god function), `mcp/server.py` (god object/facade), `models.py` (god module kernel compartilhado), `adversarial.py` (god file coeso), `nli_engine.py` (god class). `sysinit.py`, `cli/commands/orchestrator.py`, `mcp/client.py` e `wiring_auditor.py` são médios e coesos por comando/transporte.

**Risco central identificado**: decompor sem oráculo de caracterização produz regressão silenciosa (suíte verde, comportamento alterado) — o pior modo de falha em um framework que se auto-modifica.

## 2. Requisitos Alinhados (`grill-me_v2`, 2026-12-10)

1. **Ratchet, não big-bang**: os limites entram como allowlist das violações atuais; código novo já nasce dentro do teto.
2. **Oráculo antes do move**: testes de caracterização (golden `RunExecutionReport`/`TraceReport` e contrato do catálogo MCP) antes de qualquer extração.
3. **Ordem por risco × concentração**, não por tamanho; arquivos estáveis e coesos ficam fora do escopo inicial.
4. **Compatibilidade de import preservada**: `models.py` só vira pacote com re-export integral no `__init__` (48 importadores).
5. **Cada extração é 2-way door**: um PR por arquivo-alvo, com shim e `git revert` direto.
6. **6 elos preservados** (Invariante 9 / `ADR-044`): o guardrail novo deve ser conectado (CLI/MCP/prompt/registry/gate/runtime) ou declarado `OFFLINE_TOOL` com justificativa.

## 3. Opções Consideradas & Decisão

| Opção | Prós | Contras | Decisão |
|---|---|---|---|
| **A (Escolhida)**: ratchet de limites + decomposição priorizada com caracterização | Contém crescimento já hoje, reduz risco do refactor, reversível por PR | Manutenção do baseline; múltiplos PRs pequenos | **Proposta** |
| **B**: só ativar lint de complexidade | Simples | Não prova equivalência semântica; não reduz os god files existentes | Rejeitada como suficiência (vira parte de A) |
| **C**: repackaging completo + DI + quebra de imports | Remove todo o acoplamento | Janela longa de instabilidade, 1-way door parcial, risco no CLI/MCP | Rejeitada para `t0` |

## 4. Decisão & Contratos

### 4.1 Pacote (a) — Guardrails com ratchet (`IMP-0069`)

- `pyproject.toml`: `[tool.ruff.lint]` com `mccabe` (`C901 max-complexity = 10`) e `pylint` (`PLR0915 max-statements = 60`, `PLR0912 max-branches = 12`). `PLR0904` exige `preview` no ruff 0.17.6, então o teto de métodos por classe fica a cargo do verificador AST abaixo. Ofensores atuais congelados em `per-file-ignores` (ratchet, nunca adicionar arquivo novo).
- Verificador AST no `QualityGateRunner` com DTO congelado:

```python
class StructuralBudgetSeverity(str, Enum):
    WARN = "WARN"
    FAIL = "FAIL"


class StructuralBudgetViolation(_FrozenDTO):
    rule: str  # "file_loc" | "function_loc" | "class_methods"
    path: str
    symbol: str = ""
    measured: int
    limit: int
    severity: StructuralBudgetSeverity


class StructuralBudgetReport(_FrozenDTO):
    violations: tuple[StructuralBudgetViolation, ...] = ()
    baseline_size: int = 0

    @property
    def passed(self) -> bool:
        return not any(v.severity is StructuralBudgetSeverity.FAIL for v in self.violations)
```

- Tetos iniciais: arquivo FAIL > 800 LOC (WARN > 400); função FAIL > 120 LOC; classe FAIL > 15 métodos.
- Baseline em `.agents/orchestration/structural-budget-baseline.json` (violações atuais congeladas; remover uma entrada só quando o arquivo encolher).
- 6 elos: DTOs em `models.py`, export em `quality/__init__.py`, CLI `audit --structure`, tool MCP read-only `structure_audit`, domínio `quality` no `ContextAwarePromptRefiner`, `run_wiring_audit()` e disparo no `pre-push`/`Stop`.

### 4.2 Pacote (b) — Ordem de decomposição (`IMP-0070`–`IMP-0073`)

1. **`IMP-0070` `graph.py`**: extrair as fases de `run_pipeline` (557 LOC) em step executors que reutilizam os métodos `step_*` já existentes. Meta: `run_pipeline` ≤ 80 LOC; classe ≤ 15 métodos; arquivo ≤ 800 LOC.
2. **`IMP-0071` `mcp/server.py`**: registry de handlers por domínio (os `_tool_*` migram para módulos de domínio). Meta: núcleo de protocolo/dispatch ≤ 300 LOC e ≤ 10 imports internos.
3. **`IMP-0072` `models.py`**: pacote `models/` por domínio (`orchestration`, `mcp`, `system_one`, `quality`, `telemetry`, `lora`, `eval`) com re-export no `__init__` mantendo os 48 importadores intactos.
4. **`IMP-0073` `adversarial.py` + `nli_engine.py`**: 3 módulos por estágio no adversarial (regras/AST, red team, coordenação/chaos) e separação do runtime ONNX (sessão, cache, feed dict) da lógica de decisão no NLI.

Fora do escopo inicial (2-way door que pode esperar evidência de churn): `cli/commands/orchestrator.py`, `sysinit.py`, `mcp/client.py`, `wiring_auditor.py`.

### 4.3 Pacote (c) — Caracterização

- Golden transcripts por fase (`plan`, `redteam`, `transcend`, `reverify`, `tdd`, gates, checkpoint save/load/rollback) serializados e comparados antes/depois.
- Contract test que enumera o catálogo de tools de `get_capabilities()` (hoje 43 métodos, 18 tools visíveis no Code Mode) antes/depois.
- Mutation testing como oráculo de equivalência nos módulos extraídos.

## 5. Consequências, Blast Radius & Rollback

- **Positivas**: crescimento estrutural contido mecanicamente; `run_pipeline` e o server MCP passam a ser testáveis por unidade; blast radius de mudanças em `models.py` pode ser reduzido sem quebrar importadores.
- **Negativas / Riscos**: baseline do ratchet pode mascarar piora em arquivos já acima do teto (mitigado por regra "arquivo no baseline não pode crescer"); refactor sem caracterização pode alterar a ordem de efeitos colaterais de checkpoint (mitigado pelo §4.3 + reexecução da Chaos Matrix).
- **Blast Radius**: `pyproject.toml`, `quality/gate.py`, `mcp/server.py`, `orchestrator/graph.py`, `models.py`, `cli/commands/quality.py`, `prompt/refiner.py`, `.agents/orchestration/`, `tests/`.
- **Rollback**: `git revert` por PR de arquivo-alvo; desligar o budget AST por flag (`CORP_STRUCTURAL_BUDGET=off`) sem remover o lint.

## 6. Follow-ups

- Calibrar os tetos após o primeiro ciclo do ratchet (podem descer conforme os god files encolhem).
- Avaliar `ruff` `PLR0911`/`PLR0913` (returns/argumentos) numa segunda onda.
- Medir churn (`git log --since`) por arquivo antes de cada extração para confirmar prioridade.

## 7. Referências

- `ADR-026` (arquitetura CLI modular — precedente de decomposição), `ADR-044` (reachability), `ADR-052` (aceleração de suíte), `ADR-054` (contrato de fases), `ADR-060` (último ADR aceito)
- Skill `o-que-voce-faria` (protocolo Staff+ × PhD) e `Agent Guidelines` (`AGENTS.md`, Invariante 9)
