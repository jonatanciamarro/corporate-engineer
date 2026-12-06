# Lista de Bloqueio Contra "AI Hype"

Rejeite imediatamente e sinalize explicitamente se houver proposta de:

1. **Enxame Multi-Agente para Tarefa Sequencial Simples:** múltiplas personas conversando no mesmo contexto sem ganho de isolamento ou paralelismo.
2. **GraphRAG no Dia 1 para Corpus Pequeno/Médio:** extração pesada de grafo antes de medir AST/BM25 + reranker ou long-context + prefix cache.
3. **Fine-Tuning Antes de Estabilizar Eval:** treinar modelo antes de provar teto no Degrau 2 com holdout anti-leakage.
4. **Auto-Aprovação pelo Mesmo Modelo (*Self-Certification*):** mesmo LLM aprovando seu próprio código/segurança sem oráculo externo.
5. **RAG Semântico para Código-Fonte Puro:** chunking arbitrário de tokens em vez de **AST + grafo de chamadas/importações**.
6. **Segurança Baseada em "Por Favor, Não Faça X":** depender do prompt em vez de allowlists e sandbox em código.
7. **Semântica Flutuante Sem Schema:** parsing regex de texto livre quando há validação Pydantic/JSON Schema.
