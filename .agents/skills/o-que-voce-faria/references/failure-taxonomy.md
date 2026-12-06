# Taxonomia de Modos de Falha em Sistemas de IA de Fronteira

Use esta referência na **Etapa 1** e **Etapa 6** para nomear riscos mecanísticos concretos.

## 1. Acoplamento de Erros Compostos (*Compounding Cascade*)
- **Mecanismo:** Em $n$ passos sem verificação intermediária, a taxa conjunta de sucesso cai exponencialmente ($\prod p_i$), agravada porque um erro no passo 2 vira premissa autoritativa no passo 3.
- **Assinatura:** Taxa unitária > 90%, mas tarefa completa < 50%.
- **Mitigação:** Reduzir $n$, inserir checkpoints verificáveis e passar estado validado por schema em vez de histórico cru.

## 2. *Context Rot* e Interferência de Ferramentas
- **Mecanismo:** Acima de certo volume de ruído ou > 15–25 ferramentas semanticamente próximas, a atenção dispersa (*lost-in-the-middle*).
- **Mitigação:** Poda dinâmica de ferramentas por intenção, compactação para artefatos tipados e restrições críticas nas bordas do contexto.

## 3. Descalibração (*Miscalibration*) e Erro de Orientação
- **Mecanismo:** Classificadores/SLMs em dados desbalanceados emitem probabilidades extremas erradas ou invertem polaridade (ROC-AUC < 0.5).
- **Mitigação:** Medir ECE + Brier + matriz de confusão + baseline majoritário; calibrar (Platt/isotônica) em split separado antes de usar threshold.

## 4. Vazamento de Avaliação (*Eval Leakage*) e Viés de Juiz
- **Mecanismo:** Split aleatório por amostra dentro do mesmo repo/usuário permite memorização; *LLM-as-a-judge* da mesma família tem viés de verbosidade/posição.
- **Mitigação:** Split estrito por `source_group` ou tempo; permutação A/B no juiz e auditoria humana amostral.

## 5. *Reward Hacking* e Bypass Silencioso de Oráculos
- **Mecanismo:** Agentes relaxam assertions ou alteram testes para alcançar verde.
- **Mitigação:** Testes de aceitação imutáveis fora do escopo de escrita do agente, holdout oculto e mutation testing.

## 6. *Indirect Prompt Injection* & *Confused Deputy*
- **Mecanismo:** Conteúdo externo recuperado sequestra ferramentas legítimas de escrita/rede.
- **Mitigação:** Isolamento de dados vs. controle, *taint tracking* e allowlists determinísticas em código fora do LLM.
