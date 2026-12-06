# Protocolo Eval-First & Matriz Red Team

## 1. Checklist Mínimo de um Eval Harness Honesto
1. **Unidade de Split Anti-Leakage:** agrupe por `repo_id` / `user_id` / `janela_temporal` antes de dividir `train / val / holdout`.
2. **Três Baselines Obrigatórios:** baseline ingênuo (classe majoritária), baseline simples (Degrau 0/1) e candidato proposto.
3. **Métricas por Tarefa (Proibido só *Accuracy*):**
   - Classificação/Roteamento: ROC-AUC, F1 por classe rara, Brier Score e ECE em 10 bins.
   - Código/Agentes: `pass@k` e `pass^k`, falha de schema, custo por tarefa resolvida.
   - RAG: Recall@k da evidência isoladamente antes da resposta final.
4. **Higiene de Juiz LLM:** escala discreta com âncoras, permutação A/B e concordância ($\kappa$ de Cohen) com rótulos humanos.

---

## 2. Matriz Red Team do Dia 1 (5 Eixos de Ataque)

| Eixo | Ataque Concreto a Simular no Dia 1 | Condição de Aprovação |
|---|---|---|
| **Concorrência & Estado** | $N$ requisições simultâneas atualizando índice/cache/estado | Zero corrupção, zero deadlock (inferência fora de locks) |
| **Tolerância a Falhas** | Provedor retorna 429/500, JSON truncado, timeout ou crash em gate handler | Fail-closed ou fallback estruturado, zero exceção vazada |
| **Segurança / MCP / Tools** | Payload de *prompt injection* ou path traversal (`../../etc/passwd`) | Bloqueio determinístico no código/sandbox |
| **Cauda Longa & Drift** | Inputs 10x maiores ou distribuição fora do domínio | Degradação graciosa para escalonamento humano |
| **Integridade de Oráculo** | Verificar se o agente consegue passar alterando testes ou ignorando falhas | Holdout em sandbox somente-leitura |
