# Matrizes de Decisão Quantitativa & Regimes de Validade

> **Nota Epistêmica:** Os limiares abaixo são `[ESTIMATIVA — VALIDAR EM BENCHMARK LOCAL]` calibrados para workloads típicos de produção em nuvem. Sempre verifique o **Regime de Validade** antes de aplicar.

## 1. Escada da Menor Agência (Qual Degrau Escolher?)

| Sinal do Problema | Degrau Vencedor | Por que o Degrau Inferior Falha | Custo/Latência Típica (`[ESTIMATIVA]`) |
|---|---|---|---|
| Regras fechadas, parsing sintático, validação estrutural, roteamento por palavras-chave exatas | **0 — Determinístico** | N/A (teto máximo de confiabilidade) | < 1 ms / ~\$0 |
| Classificação binária/multiclasse estável, triagem de risco, reranking, extração simples com < 20 classes | **1 — Heurística + SLM / Cross-Encoder** | Regras puras falham em sinonímia e paráfrase | 5–40 ms CPU/GPU local / fração de centavo por 1k req |
| Síntese em texto, extração complexa zero/few-shot, tradução semântica com saída tipada | **2 — Chamada LLM Única (Schema Estrito)** | SLM perde em raciocínio composicional ou cauda longa aberta | 300 ms–3 s / \$0.1–\$5 por 1k req |
| Tarefa exige descoberta iterativa dependente de resultado intermediário + existe oráculo verificável | **3 — Agente Único Confinado** | Chamada única não observa o feedback do ambiente | 3–60 s / variável com número de turnos |
| Isolamento estrito de segredos/privilégios entre leitura hostil e mutação, OU exploração paralela independente | **4 — Multi-Agente** | Agente único mistura contexto hostil no mesmo espaço mutável | Alto / exige coordenação |

**Sensibilidade:** Se a latência P99 exigida for `< 100 ms`, Degraus 2–4 são estruturalmente inviáveis no caminho síncrono (só entram assincronamente ou via cache semântico pré-computado).

---

## 2. Recuperação: Determinístico/Léxico vs. RAG Híbrido vs. Long-Context vs. GraphRAG

| Critério | Léxico/AST + Reranker | RAG Híbrido (BM25 + Denso + Rerank) | Long-Context + Prefix Cache | GraphRAG / Índice Relacional |
|---|---|---|---|---|
| **Melhor Regime** | Código-fonte, logs estruturados, identificadores exatos | Corpus > 500k tokens, alta atualização, consultas localizáveis | Corpus < 200k tokens, reuso do mesmo prefixo (> 70% hit) | Consultas *multi-hop* explícitas sobre entidades |
| **Modo de Falha Principal** | Sinonímia semântica aberta | Perda de contexto global, chunking quebrando invariantes | *Context rot* + custo de prefill sem cache hit | Custo/erro de extração do grafo + rigidez |
| **Gatilho de Migração** | Recall de evidência < 75% por falta de similaridade conceitual | Perguntas exigem cruzar > 10 trechos desconexos | Corpus ultrapassa janela efetiva ou *cache miss* explode custo | Perguntas exigem travessia transitiva de 3+ saltos |

---

## 3. Adaptação: Prompt/Context Engineering vs. SFT/LoRA vs. RL (DPO/GRPO)

| Estratégia | Pré-requisito Obrigatório | Quando Vence | Quando Falha / Evitar |
|---|---|---|---|
| **Prompting + Few-Shot + Oráculo** | Iteração rápida e formato claro | $t_0$ quase sempre; requisitos mutáveis | Alto volume (> 100k req/dia repetitivas) |
| **Destilação / SFT (ou LoRA)** | > 500–2.000 pares limpos validados por holdout + eval estável | Reduzir custo/latência 10–50x em tarefa estreita | Tarefa muda semanalmente; dados ruidosos |
| **RL / Preferência (DPO/GRPO)** | Recompensa verificável (testes, compilador) ou juiz auditado | Otimizar trajetórias multi-passo com sinal verificável | Sem verificador robusto → *Goodhart / reward hacking* |

---

## 4. Física de Inferência & Dimensionamento (`[PRIMEIROS PRINCÍPIOS]`)

- **Memória de KV-Cache por token**:
  $$\text{Bytes/token} = 2_{\text{(K e V)}} \times n_{\text{layers}} \times n_{\text{kv\_heads}} \times d_{\text{head}} \times \text{bytes\_por\_param}$$
- **Implicação de Design:** priorize saídas curtas estruturadas, prefixos estáticos no topo do prompt (*KV prefix cache hit*) e SLM/classificador na entrada para filtrar tráfego.
