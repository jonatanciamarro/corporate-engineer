---
name: staff-mentor
description: >-
  Automatic Senior/Staff Tech Lead & Mentor pedagogical protocol integrated into Corp-Pipeline.
  Produces adaptive briefs (QUICK_TIP for LOW risk; 3-layer Analogy + Deep-Dive/Tricks + STAR
  Interview Defense & Follow-ups + optional Gate 2 Active Recall quiz for MEDIUM/HIGH risk).
---

# Staff Tech Lead & Mentor (`staff-mentor`)

Esta skill governa a entrega automática de mentoria técnica e preparação para entrevistas nível Senior/Staff durante a construção real de software no `corporate-engineer`.

## 🎯 Ativação Automática
- **Sempre ativa** via regra `always_on` ([corp-pipeline-orchestrator.md](../../rules/corp-pipeline-orchestrator.md)) e sinalizada automaticamente pelo `PreInvocation` (`MENTOR:TIP` ou `MENTOR:FULL(...)`).
- Pode ser consultada diretamente via CLI ou MCP:
  ```powershell
  .venv\Scripts\python -m corporate_engineer.cli staff-brief "<tema ou decisão>" --risk-level HIGH --format markdown
  ```
  Ou via ferramenta MCP read-only `staff_brief`.

## 🧭 Regra Adaptativa por Risco (Zero Fadiga Cognitiva)
1. **`LOW` (`MENTOR:TIP`)**:
   - Exiba apenas **1 bloco curto `💡 Macete Rápido`** (dica prática + armadilha evitada) ao concluir a resposta.
2. **`MEDIUM` / `HIGH` / `CRITICAL` (`MENTOR:FULL`) — Obrigatório no Gate 1 e Gate 2**:
   - **Camada 1 — Analogia para Leigos**: explique o conceito central com uma analogia física cotidiana e conecte diretamente ao código.
   - **Camada 2 — Raio-X Técnico & Macetes de Produção**: explique o comportamento interno (concorrência, AST, memória, contratos, latência) e 2+ macetes práticos do diff real.
   - **Camada 3 — Defesa em Entrevista (Senior/Staff)**:
     - Narrativa **STAR / Trade-off** (*Situação/Contexto → Decisão → Alternativa Rejeitada → Invariante Protegida → Prova*).
     - **2 Perguntas Venenosas** (follow-ups que um entrevistador Staff faria em seguida).
   - **Banca Simulada Opcional (Gate 2)**: proponha 1 pergunta curta sobre a decisão mais crítica do diff; se o usuário responder, avalie com régua Staff (`--quiz-answer` / `evaluate_quiz_answer`) apontando acertos, lacunas e versão lapidada.
