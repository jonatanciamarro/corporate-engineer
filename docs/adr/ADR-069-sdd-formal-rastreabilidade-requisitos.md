# ADR-069: SDD Formal — Specs Versionáveis por IMP com Rastreabilidade Requisito↔Teste (`IMP-0125`)

- **Status**: Aceito (Accepted) — síntese automática do `grill-me_v2` em 2026-12-26; plano em `docs/plans/PLAN-IMP-0125-sdd-formal.md`
- **Data**: 2026-12-26
- **Autores / Decisores**: Engenheiro Responsável (entrevista `grill-me_v2`, 5 níveis) & Corp-Pipeline Master Orchestrator

## Contexto e Drivers de Decisão

O pipeline já era spec-driven na prática (`grill-me_v2` → ADR → `plan_v2` + DTOs), mas a spec não era um artefacto único versionável e conferível: plano era artefato de chat, ADR registrava decisões (não requisitos/testes) e nada auditava mecanicamente "este requisito foi coberto por este teste". O piloto BDD (`IMP-0124`, ADR-068) criou a camada executável (cenários `.feature`); faltava a camada de requisitos rastreáveis acima dela.

## Opções consideradas

| Opção | Prós | Contras |
|---|---|---|
| **A. `docs/specs/IMP-XXXX/` + checker no `ContractEnforcer`** | Sem módulo novo (Invariante 9 intacta); spec diffável no PR; reusa `audit --contracts` e seus testes | Novo `_check_*` num arquivo já grande exige cirurgia mínima e tipada |
| B. Módulo novo `quality/spec_checker.py` | Separação limpa de responsabilidade | 6 elos da Invariante 9 ou `OFFLINE_TOOL` — custo desproporcional ao piloto |
| C. Requisitos dentro do ADR | Zero estrutura nova | ADR mistura decisão e requisito; impossível cruzar com testes por ID sem parser frágil |
| Matching semântico (NLI/LLM) vs IDs determinísticos | Sem IDs manuais | Falsos positivos/negativos, custo e latência no audit — rejeitado (Degrau 0 basta) |

## Decisão (árvore `grill-me_v2`)

1. **Escopo (N1)**: obrigação de spec apenas para `IMP`s `MEDIUM`/`HIGH` **novos** a partir do merge; `LOW` no fast-path. Pilotos: auto-spec do `IMP-0125` + fixture retroativa do `IMP-0124` só como massa de teste do checker.
2. **Arquitetura (N2)**: artefactos em `docs/specs/IMP-XXXX/{requirements,design,tasks}.md`, gerados do ADR/`plan_v2` no Gate 1; checker como `_check_spec_traceability` read-only no `ContractEnforcer` existente, via `audit --contracts`. ADR continua a fonte das decisões; spec é o requisito testável, com link bidirecional.
3. **NFR/matching (N3)**: IDs estáveis `REQ-IMP-XXXX-NN`; testes citam o ID (nome/docstring); checker cruza conjuntos por regex — determinístico, sem rede/LLM.
4. **Segurança (N4)**: segredo na spec = `BLOCK` (padrões do secret scanner); caminho absoluto local = `WARN`.
5. **Rollout (N5)**: órfãos (requisito sem teste / teste sem requisito) = `WARN` nesta rodada (calibração); `BLOCK` após 1 ciclo verde com specs reais (ratchet).

## Consequências e ações subsequentes

- Fase 2 do `IMP-0125` escreve os testes do checker (RED) incluindo a Chaos Matrix da dialética; Fase 3 implementa o `_check_*`, os pilotos de spec e o wiring em `corp-pipeline` SKILL (Fase 1.3/Gate 1) + `plan_v2`.
- Gate 1/Gate 2 passam a conferir cobertura de requisitos além da suíte verde.
- Base para futuro codegen (MDD) sem adotá-lo agora; promoção WARN→BLOCK exige ciclo verde registrado.
