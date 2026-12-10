# ADR-054: `PhaseContractAuditor` — Contrato Executável de Ordem de Fases & Pré-Condições de Gate

- **Status**: Aceito (implementado com TDD)
- **Data**: 2026-12-09
- **Ticket / Melhoria**: `IMP-0063`
- **Autores**: Corp-Pipeline Master Orchestrator
- **Relacionado**: [ADR-053](ADR-053-phase0-refiner-context-oqvf-and-gate-mentor.md), [ADR-044](ADR-044-runtime-reachability-audit.md)

---

## 1. Contexto & Drivers de Decisão

A ordem das fases do Corp-Pipeline vivia apenas em prosa e em testes pontuais. A correção da ADR-053 expôs que reordenações e pré-condições quebradas eram invisíveis a portões verdes:

1. O `o-que-voce-faria` opinava antes da injeção de contexto.
2. O mentor era gerado antes da decisão que deveria ensinar.
3. O Gate 2 era avaliado **antes** de `audit_passed`, podendo recomendar `CONFIRM` e o pipeline retornar `AUDIT_FAILED`.
4. `wiring_passed` chegava ao Gate 2 como `True` fora do modo estrito.

`RuntimeReachabilityAudit` garante *alcançabilidade*, mas não garante *ordem de execução*.

## 2. Decisão

Criar `quality/phase_contract.py` com:

- **`PhaseEventRecorder`**: gravação em `ContextVar` (isolada por contexto/thread, com `RLock` para contextos compartilhados). É no-op fora de um bloco `capture()`, então o custo em produção é uma leitura de `ContextVar`.
- **`PhaseContractAuditor`** com `PHASE_CONTRACTS` declarativo (`PhaseOrderRule`): regras de ordem e de **pré-condição**.
  - `P0-REF-CTX`, `P0-CTX-OQVF`, `P0-OQVF-MENTOR`
  - `G1-ADV-MENTOR`
  - `G2-AUDIT-ADV`, `G2-ADV-MENTOR`
- Semântica: uma regra `before → after` só se aplica se `after` foi observado; se `after` existe sem `before`, é violação de pré-condição; se ambos existem fora de ordem, é violação de ordem.
- **Instrumentação nos caminhos vivos**: `anticipator.py` (Fase 0) e `graph.py` (`step_gate_1`, `step_gate_2` e o passo de auditoria antes do Gate 2).
- **Exposição nos 6 elos**: DTOs em `models.py`, export em `quality/__init__.py`, flag `audit --phases`, domínio `quality` no `ContextAwarePromptRefiner`, tool MCP read-only `phase_contract` e verificação pelo wiring audit.

## 3. Opções Consideradas

| Opção | Prós | Contras | Decisão |
|---|---|---|---|
| **A (Escolhida)**: contrato declarativo + recorder em `ContextVar` + auditor puro + integração MCP/CLI | Auditável, determinístico, barato, falha no CI em regressão de ordem | Exige instrumentar cada motor e os 6 elos de wiring | **Aceita** |
| **B**: apenas testes pontuais de ordem | Zero código novo | Não é reutilizável; cada nova regra exige teste manual e o MCP não expõe nada | Rejeitada |
| **C**: auditoria estática por AST da ordem de chamadas em `src/` | Sem instrumentação | Frágil a refatorações e não cobre pré-condições de runtime | Rejeitada |

## 4. Consequências

- **Positivas**: a ordem deixa de ser prosa; qualquer reordenação futura falha de forma explícita. O parecer do Gate 2 não pode mais ser emitido antes da auditoria.
- **Negativas / mitigação**: cada fase precisa emitir eventos; o recorder é opt-in (`capture()`), portanto não há overhead quando a auditoria não está ativa.

## 5. Evidência TDD

`tests/test_phase_contract_auditor.py` (10 testes):

- DTOs congelados e retrocompatíveis.
- Recorder no-op fora de `capture()` e sequência monotônica dentro.
- Auditor passa na ordem canônica e detecta inversão (`P0-REF-CTX`) e pré-condição (`G2-AUDIT-ADV`).
- Instrumentação viva da Fase 0 e do pipeline completo satisfaz o contrato.
- Isolamento de contexto em 8 threads.
- Flag `audit --phases`, tool MCP `phase_contract`, export e mapeamento no refiner.
