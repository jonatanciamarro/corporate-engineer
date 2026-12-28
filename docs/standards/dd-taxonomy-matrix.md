# Taxonomia *DD & Matriz de Adoção por Risco

> **Status**: canônico (IMP-0127, 2026-12-27). Fonte de verdade para "qual método usar quando".
> **Guardas anti-teatro**: todo método novo exige RED executável ou checker mecânico no pre-flight; fast-path `LOW` isento; uma frente por onda; medir antes/depois.

## 1. Taxonomia (o que já existe no repo)

| Método | Tipo | Onde vive (evidência) | O que prova |
|---|---|---|---|
| **TDD** (Shift-Left) | teste primeiro | Corp-Pipeline Fase 2; `tests/` antes de `src/` | comportamento correto (RED→GREEN) |
| **EDD** (*Evaluation*-Driven) | scorecard | `ADR-005`, `SemanticCodeEvaluator`, pre-flight/gate | qualidade semântica 0–100 antes de promover |
| **Evidence-Driven** (dialética) | evidência executável | `ADR-059`, `adversarial/` | decisão/veredito sustentado por probe, não opinião |
| **BDD/ATDD** | critério executável | `IMP-0124`/`ADR-068`, `tests/features/*.feature`, `pytest-bdd` | critério de aceite Given/When/Then amarrado ao RED |
| **SDD formal** | spec versionada | `IMP-0125`/`ADR-069`, `docs/specs/IMP-XXXX/{requirements,design,tasks}.md`, checker `spec-traceability` | rastreabilidade requisito↔teste (órfãos = BLOCK após calibração) |
| **Contract-Driven (externo)** | contrato consumidor | `IMP-0126`/`ADR-070`, `tests/contracts/mcp_consumer_contract.json`, `tests/test_mcp_hooks_consumer_contract.py` | schema MCP/hooks não driftam silenciosamente |
| **PBT** | propriedade | Hypothesis (`pyproject.toml`), `tests/` | invariantes sob entrada gerada |
| **Mutation** | força do teste | `MutationTestingEngine`, `mutation-nightly.yml` (`IMP-0099/0110`) | testes realmente detectam defeitos |
| **Chaos** | resiliência | testes chaos (ex.: launcher hermético `IMP-0085`) | falha controlada não corrompe invariantes |

Ausentes/deferidos: **MDD/codegen** (brainstorm registrado `IMP-0130`, `SAVED_NOT_APPROVED`; aguarda Gate 1; SDD j? calibrado). Threat/Abuse-Driven (`IMP-0128`) e DDD-lite (`IMP-0129`) j? vivos/VERIFIED.

## 2. Matriz de adoção por tier de risco

| Método | LOW (fast-path) | MEDIUM | HIGH |
|---|---:|---:|---:|
| TDD (RED→GREEN) | obrigatório | obrigatório | obrigatório |
| EDD scorecard / pre-flight | obrigatório | obrigatório | obrigatório |
| Evidence-Driven (dialética/probe) | dispensado | obrigatório (1.5–1.7/Gate) | obrigatório (1.5–1.7/Gate) |
| BDD/ATDD `.feature` | dispensado | **obrigatório por padrão** (critérios de aceite da Fase 1.2) | **obrigatório por padrão** |
| SDD spec (`docs/specs/IMP-XXXX`) | dispensado | **obrigatório** (pilotos IMP-0124/0125; checker ativo) | **obrigatório** |
| Contract-Driven (MCP/hook/DTO fronteira) | se tocar contrato | obrigatório se tocar contrato | obrigatório se tocar contrato |
| PBT (Hypothesis) | opcional | recomendado (invariantes/parse/estado) | recomendado/obrigatório p/ núcleo crítico |
| Mutation | noturno/amostra | noturno/amostra (gate de tendência) | noturno + foco no diff |
| Chaos | opcional | recomendado p/ integração/resiliência | obrigatório p/ caminho crítico |

> "Obrigatório se tocar contrato" = qualquer mudança em schema de tool MCP, hook, ou DTO de fronteira com consumidor declarado exige atualização de manifesto/teste de contrato no mesmo PR.

## 3. Calibração (ratchet)

- `spec-traceability` (`audit --contracts`): **BLOCK** para órfão (REQ sem teste), citação inexistente, ID duplicado e caminho absoluto local; **BLOCK** para segredo em spec. Calibrado em 2026-12-27 (IMP-0127) após pilotos IMP-0124/IMP-0125 verdes e 0 violações no baseline real (critério original: "WARN até 1 ciclo verde"). `docs/specs` ausente = no-op.
- BDD: piloto IMP-0124 verde; passa a ser default operacional MEDIUM/HIGH (já refletido no `corp-pipeline` skill Fases 1.2/2).
- Contrato MCP/hooks: manifesto IMP-0126 verde; fronteira interna DTO estendida na onda 2 (IMP-0127): `internal_dtos` no manifesto (`ContractAuditReport`, `ContractViolation`) com teste RED?GREEN.
- `threat-traceability` (`audit --contracts`): **BLOCK** para ?rf?o (THR sem teste), cita??o inexistente, ID duplicado; **BLOCK** para segredo/caminho absoluto em threats.md (herda `scan_spec_safety`). Calibrado em 2026-12-27 (ratchet p?s-ciclo verde IMP-0128, mesmo crit?rio do spec-traceability). `docs/specs/*/threats.md` ausente = no-op.

## 4. Como usar (atalho)

1. Classifique risco (LOW/MEDIUM/HIGH) no Gate 0/1.
2. Para MEDIUM/HIGH: escreva spec SDD (`requirements/design/tasks`) + cenários BDD dos critérios de aceite antes do código.
3. Rode TDD (RED→GREEN), depois pre-flight (`audit --contracts --wiring --strict`).
4. Se tocou contrato MCP/hook/DTO de fronteira: atualize manifesto/teste de contrato no mesmo PR.
5. Registre evidência no PR (`Closes #IMP-XXXX`, RED/GREEN, gates).

## 5. Referências

- `ADR-005` (EDD scorecard), `ADR-059` (evidence-driven), `ADR-068` (BDD/ATDD), `ADR-069` (SDD formal), `ADR-070` (contrato MCP/hooks).
- `.agents/skills/corp-pipeline/SKILL.md`, `.agents/skills/grill-me_v2/SKILL.md`, `.agents/skills/plan_v2/SKILL.md`.
- `src/corporate_engineer/quality/contract_enforcer.py` (`spec-traceability`), `tests/contracts/mcp_consumer_contract.json`.
