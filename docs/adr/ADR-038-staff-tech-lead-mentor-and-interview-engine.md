# ADR-038: Staff Tech Lead & Mentor Engine Automático Integrado ao Corp-Pipeline (`IMP-0045`)

- **Status**: Aceito (Accepted) — Planejado na branch `feat/IMP-0045-staff-mentor-engine`
- **Data**: 2026-11-29
- **Autores / Decisores**: Corp-Pipeline Master Orchestrator & Engenheiro Responsável
- **Ticket / Contexto**: `IMP-0045` / Integração nativa de avaliação Senior/Staff Tech Lead, defesa de entrevista (STAR + Follow-ups), explicação por analogia para leigos e modo opcional de Banca Simulada no fluxo automático do Corp-Pipeline

---

## 1. Contexto e Declaração do Problema

O `corporate-engineer` automatiza planejamento (`grill-me_v2`, `plan_v2`), validação dialética (`AdversarialLoopCoordinator`), TDD Shift-Left e auditoria de qualidade (`CapabilityWiringAuditor`, `SemanticCodeEvaluator`, `BlastRadiusAnalyzer`). Entretanto:

1. **Lacuna de Transferência de Conhecimento**: O desenvolvedor recebe código, ADRs e relatórios técnicos prontos sem uma camada pedagógica progressiva que explique *como funciona* (analogia intuitiva para leigos), *o que quebra em produção* (raio-X técnico e macetes práticos) e *como defender a decisão* em uma entrevista técnica real nível Senior/Staff.
2. **Risco de Verbosidade em Tarefas Triviais**: Injetar explicações longas em qualquer tarefa causaria fadiga cognitiva e inflaria o orçamento de contexto enxuto definido pelo `ADR-036` (`<= 300` chars no hook `PreInvocation`).
3. **Necessidade de Ancoragem Determinística & Auto-Wiring (Regra 9)**: A camada de mentoria não deve depender apenas de prompts soltos; precisa existir como motor tipado (`_FrozenDTO`), CLI (`staff-brief`), ferramenta MCP read-only (`staff_brief`), acoplamento ao `ProactiveAnticipator`/`PreInvocation`, mapeamento no `ContextAwarePromptRefiner` e cobertura AST no `CapabilityWiringAuditor`.

---

## 2. Opções Consideradas

| Critério | Opção A: Full Auto-Wired (Escolhida) | Opção B: Enxuto (Somente `.agents/`) |
|---|---|---|
| **Conformidade Regra 9 (`AGENTS.md`)** | 100% aderente aos 5 elos (DTOs, `__all__`, CLI, `PromptRefiner`, `wiring_auditor`) | Não adiciona código em `src/`, mas sem contratos determinísticos nem CLI/MCP |
| **Ancoragem em Evidências Reais** | Consome `BlastRadiusAnalyzer`, `AdversarialLoopCoordinator` e `SemanticCodeEvaluator` | Depende exclusivamente da janela de contexto do LLM |
| **Controle de Ruído (`ADR-036`)** | Disparo adaptativo determinístico (`LOW` → macete curto; `MEDIUM/HIGH` → dossiê 3 camadas) | Dependente de aderência textual do prompt |
| **Complexidade de Implementação** | Média (M) — 1 módulo novo + wiring em CLI/MCP/Refiner/hooks + `.agents/` | Baixa (S) |

---

## 3. Decisão de Arquitetura

1. **Motor Determinístico `StaffMentorEngine` (`src/corporate_engineer/orchestrator/staff_mentor.py`)**:
   - Recebe `topic` / `prompt`, `risk_level`, `target_files`, `workspace_root`, e evidências opcionais de `BlastRadiusAnalyzer`, `AdversarialLoopCoordinator` e `SemanticCodeEvaluator`.
   - **Disparo Adaptativo por Risco**:
     - `LOW`: emite `StaffMentorDepth.QUICK_TIP` (apenas 1 `ProductionTipBlock` curto e direto).
     - `MEDIUM` / `HIGH` / `CRITICAL`: emite `StaffMentorDepth.FULL_STAFF_DOSSIER` com as 3 camadas progressivas (`LaymanAnalogyBlock`, `list[ProductionTipBlock]`, `InterviewDefenseBlock` com narrativa STAR + 2 follow-ups de Staff Engineer) e `StaffQuizQuestion` para o modo opcional de Banca Simulada (`evaluate_quiz_answer()` → `StaffQuizFeedback`).
2. **Contratos Imutáveis `_FrozenDTO` (`src/corporate_engineer/models.py`)**:
   - Novos DTOs congelados: `StaffMentorDepth`, `LaymanAnalogyBlock`, `ProductionTipBlock`, `InterviewDefenseBlock`, `StaffQuizQuestion`, `StaffQuizFeedback`, `StaffBriefReport`.
   - Extensão retrocompatível em `AnticipationPlan` com `staff_brief: StaffBriefReport | None = None` e `staff_brief_summary: str = ""`.
3. **Acoplamento Automático & Orçamento de Contexto (`anticipator.py`, `hooks_runner.py`, `.agents/`)**:
   - `ProactiveAnticipator.anticipate()` popula `staff_brief` automaticamente e `hooks_runner.generate_pre_invocation_hook_output()` injeta apenas a tag compacta `MENTOR:TIP` ou `MENTOR:FULL` mantendo estritamente o teto `<= 300` caracteres no Turno 1 (`{}` nos turnos seguintes).
   - Regra `always_on` (`corp-pipeline-orchestrator.md`), skill `corp-pipeline`, `plan_v2`, nova skill `DAILY` `staff-mentor` e persona `staff-tech-lead-mentor.md` automatizam a apresentação das 3 camadas no chat (e Banca Simulada opcional no Gate 2).
4. **CLI, MCP Read-Only & Auto-Wiring (5 Elos)**:
   - Subcomando `corporate-engineer staff-brief` (`cli/commands/orchestrator.py`, `cli/parser.py`, `cli/main.py`).
   - Ferramenta MCP read-only `staff_brief` (`mutating=False`) em `mcp/server.py` com confinamento estrito de caminho (`_resolve_safe_path`) e zero vazamento de segredos.
   - Exportação em `orchestrator/__init__.py` e `__init__.py`; mapeamento de domínio `"mentor"` em `ContextAwarePromptRefiner.DOMAIN_KEYWORDS`; suíte Shift-Left TDD em `tests/test_staff_mentor_engine.py`.

---

## 4. Consequências e Trade-offs

- **Positivas**:
  - Todo trabalho no repositório gera aprendizado prático estruturado e portfólio real de defesa nível Senior/Staff ancorado nos dados AST/Red-Team do projeto.
  - Zero poluição de contexto em tarefas triviais (`LOW`) e preservação integral do limite `<= 300` chars no `PreInvocation`.
- **Mitigações**:
  - Se o workspace não tiver repositório Git ou arquivos-alvo existentes, `StaffMentorEngine` degrada graciosamente com fallback seguro sem levantar exceções não tratadas.
  - Caminhos passados para `target_files` ou `workspace_root` no servidor MCP são validados via `_resolve_safe_path()` contra path traversal.
