# PLAN-IMP-0125 — SDD Formal: Specs Versionáveis com Rastreabilidade

> **Status**: `AWAITING_GATE_1` · **Risco**: MEDIUM · **RequestFeedback**: true · **UserFacing**: true
> **Protocolo**: Fase 0 (`prompt refine` → domínio `quality`; `sysinit` READY 7/7; `gate-advise` GATE_1 = `CONFIRM`) → `grill-me_v2` executado literalmente (5 níveis, via `ask_question`) → ADR-069 → este `plan_v2` → dialética → Gate 1.

## 1. Declaração do Problema & Drivers de Negócio

Ticket: `IMP-0125`. Drivers: (a) spec não é artefacto único versionável/conferível — plano é chat, ADR é decisão, nada cruza requisito↔teste; (b) na rodada `IMP-0124` o `grill-me_v2` foi dispensado e o `plan_v2` seguido à mão. Métricas de sucesso: piloto `MEDIUM` com spec versionada + checker reportando órfãos nos dois sentidos; `audit --contracts` PASS no repo real; zero órfãos novos de wiring.

Decisões do `grill-me_v2` (ADR-069): obrigação só para `IMP`s **novos** `MEDIUM`/`HIGH`; artefactos em `docs/specs/IMP-XXXX/{requirements,design,tasks}.md`; checker `_check_spec_traceability` no `ContractEnforcer` existente; matching por IDs determinísticos `REQ-IMP-XXXX-NN`; segredo na spec = `BLOCK`; órfãos = `WARN` até 1 ciclo verde (ratchet).

## 2. Matriz de Trade-offs de Arquitetura

| Critério | A (recomendada): checker no `ContractEnforcer` | B: módulo novo `quality/spec_checker.py` | C: requisitos dentro do ADR |
|---|---|---|---|
| Arquitetura | Novo `_check_*` + 2 helpers de módulo; id `spec-traceability` nos escopos `docs`/`all` | Domínio novo com DTO/CLI/refiner/hook (6 elos) | Sem estrutura nova |
| Latência (audit) | Regex sobre `docs/specs` + `tests/*.py`: ~ms, offline | Idem | Parser frágil de seções do ADR |
| Custo/complexidade | Baixo; 1 método a mais (`class_methods` 17→18 no baseline estrutural, justificado) | Alto p/ o piloto | Baixo, mas mistura decisão/requisito |
| Tolerância a falhas | `docs/specs` ausente = no-op (retrocompatível) | Idem | N/A |
| Reversibilidade | 2-way door: remover check + specs | 2-way door mais cara | Difícil desfazer ADRs |
| Superfície de falha | `contract_enforcer.py` (blast radius 15 arq/43 símb/14 suítes) | Espalhada em 6 elos | Ambiguidade permanente |

## 3. Contratos Formais & DTOs (Shift-Left)

Sem DTO novo: reusar `ContractViolation`/`ContractSeverity` existentes.
Contrato do checker (definido antes do código; testes da Fase 2 nascem dele):

- **Entrada**: workspace com `docs/specs/IMP-XXXX/requirements.md` (+ `design.md`/`tasks.md` informativos) e `tests/**/*.py`.
- **IDs**: regex `REQ-IMP-\d{4}-\d{2}`; conjunto por `IMP` a partir de `requirements.md`.
- **Citações**: mesma regex sobre o texto dos testes. Órfão A (REQ sem citação) → `WARN spec-traceability`; órfão B (citação sem REQ no `requirements.md` do `IMP`) → `WARN spec-traceability`; ID duplicado na mesma spec → `WARN`.
- **Segurança**: padrão de segredo em qualquer ficheiro da spec → `BLOCK`; caminho absoluto local (`X:\` ou `/home/`, `/Users/`) → `WARN`.
- **Compatibilidade**: sem `docs/specs/` → nenhuma violação (no-op); escopos afetados: `docs` e `all` de `_SCOPES`.
- **Pilotos**: `docs/specs/IMP-0125/` (auto-spec) e `docs/specs/IMP-0124/` (fixture retroativa; REQs derivados do ADR-068, citados pelos testes BDD existentes).

## 4. Modelagem de Ameaças, Red Team & Transcendência (STRIDE / Dialectic)

- **Spoofing**: checker é read-only/offline; nenhuma identidade nova.
- **Tampering**: IDs são texto; adulterar spec para citar IDs inexistentes gera órfão B (WARN) — telemetria, não confiança.
- **Repudiation**: violações carregam `contract_id`+detalhe auditável no relatório/`audit --contracts`.
- **Information Disclosure**: spec com segredo → `BLOCK` (N4); spec não deve conter credencial/PII/caminho absoluto.
- **DoS**: scans limitados a `docs/specs/**` + `tests/**/*.py` do workspace, sem rede; ficheiros grandes de teste são o teto natural da suíte.
- **Elevation of Privilege**: nenhum comando novo, nenhuma tool MCP nova; `ContractEnforcer` já roda nos hooks.

Dialética adversarial obrigatória antes do Gate 1 (`corporate-engineer dialectic`, MEDIUM): invariantes viram Chaos Matrix na Fase 2 — (i) segredo fake na spec → `BLOCK`; (ii) órfãos A+B simultâneos → 2 `WARN` e `passed` preservado (calibração); (iii) `docs/specs` ausente → no-op; (iv) ID duplicado → `WARN`.

## 5. Estratégia de Rollback & Blast Radius

- **Blast radius** (`contract_enforcer.py`): 15 arquivos, 43 símbolos, 14 suítes (comando cirúrgico do CLI: `test_contract_enforcer_auto_pipeline`, `test_phase_contract_auditor`, `test_auto_wiring_integrity`, wiring/reachability, sysinit, step_defs BDD etc.).
- **Orçamento estrutural**: `class_methods:ContractEnforcer` 17→18 no baseline.json **com justificativa neste plano** (1 método novo é a feature); audit de estrutura deve continuar PASS.
- **Rollback cirúrgico**: remover id de `_SCOPES` + método/helpers + specs piloto + bump do baseline; `audit --contracts` volta ao comportamento anterior, suíte intacta.

## 6. Roteiro Cirúrgico de Execução

1. **Fase 2 (RED)**: `tests/test_spec_traceability_imp0125.py` cobrindo §3/§4 (órfãos A/B, duplicado, segredo BLOCK via token montado em runtime p/ não tripar o secret scanner do próprio repo, no-op sem specs, caminho absoluto WARN) + wiring-test (skills citam `docs/specs`).
2. **Fase 3 (GREEN)**: `_check_spec_traceability` + helpers + `_SCOPES` em `contract_enforcer.py`; bump `class_methods` 17→18; specs piloto `IMP-0125`/`IMP-0124`; edições em `corp-pipeline` SKILL (1.3/Gate 1), `plan_v2` SKILL (artefacto SDD) e workflow `pipeline.md`.
3. **Fase 4**: pre-flight completo + `audit --wiring --strict` + `audit --contracts` com **zero** `spec-traceability` no repo real.
4. **Gate 2 → Fase 5/6**: branch `feat/IMP-0125-sdd-formal` via `pr_automator`, push pré-PR, CI, merge, turnover (se autorizado como na rodada anterior).

## 7. Síntese Pedagógica & Defesa Staff (`staff-mentor`)

- **Analogia**: planta hidráulica com etiqueta de lacração — antes de quebrar a parede (mudar o `ContractEnforcer`, blast radius 15 arq.), a planta (spec com IDs) diz quem fica sem água; o checker é a inspeção que confere lacre por lacre.
- **Macete de produção**: não adicionar métodos ao god object "porque já está lá" sem medir — aqui o +1 método é medido no baseline estrutural (17→18 justificado) e a lógica pesada vai para helpers de módulo testáveis isoladamente.
- **Defesa STAR**: situação — requisito sem prova executável; tarefa — rastreabilidade mecânica sem teatro; ação — IDs determinísticos + checker read-only com WARN→BLOCK em ratchet; resultado — Gate confere cobertura de requisitos, não só suíte verde. Pergunta venenosa antecipada: "regex sobre texto de teste não confunde menção em comentário com cobertura?" — mitigação: citação exige o ID estável completo; falso positivo vira WARN inspecionável nesta rodada (calibração), nunca BLOCK cego.
