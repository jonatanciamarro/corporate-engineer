# Backlog Contínuo de Melhorias (`improvement-backlog.md`)

> **Repositório Persistente de Oportunidades de Evolução do Framework**  
> *Governança estrita: Descoberta → Recomendação → Salvamento com Aprovação do Usuário → Implementação.*

---

## 1. Protocolo de Governança do Backlog

Este catálogo preserva ideias e melhorias identificadas pelo **Corp-Pipeline Master Orchestrator**, garantindo que nenhuma oportunidade valiosa seja perdida ou implementada sem aprovação prévia.

### Estados do Ciclo de Vida:
- `PROPOSED`: Descoberta inicial pela inteligência do orquestrador; aguardando apreciação do usuário.
- `SAVED_NOT_APPROVED`: Usuário aprovou o salvamento para backlog, mas ainda não autorizou a implementação.
- `APPROVED`: Usuário autorizou formalmente o início do desenvolvimento.
- `IN_PROGRESS`: Em desenvolvimento ativo seguindo o Corp-Pipeline (Fase 1 a 5).
- `IMPLEMENTED`: Código implementado e pre-flight aprovado com testes verdes.
- `VERIFIED`: Validado formalmente em produção ou mergeado no branch principal.
- `REJECTED`: Analisado e descartado com justificativa documentada.
- `DEFERRED`: Postergado para milestones futuras.
- `SUPERSEDED`: Substituído por uma proposta ou arquitetura mais moderna.

---

## 2. Tabela de Registro Geral de Melhorias

> Índice aposentado em 2026-12-22 (`IMP-0094`): a tabela parou no `IMP-0054` e duplicava
> os status das seções detalhadas (Seção 3), gerando drift de registro. Fonte única de
> verdade: as seções `### 🔹 IMP-XXXX` abaixo, na ordem do ID.

---

## 3. Especificação Detalhada das Propostas

---

### 🔹 IMP-0001: Detecção Automática do `.venv` no `stack_detector.py`
- **Categoria**: `AUTOMATION` | `RELIABILITY`
- **Status**: `VERIFIED`
- **Data de Descoberta**: 2026-11-19
- **Problema / Limitação Atual**: No Windows, se o desenvolvedor executa `pytest` ou `python` pelo terminal padrão sem o `.venv` ativado no path, o Python global pode não conter as dependências instaladas (`hypothesis`, `pytest-cov`, `pydantic`), causando falhas falsas. O `stack_detector.py` atualmente emite comandos genéricos como `pytest` ao invés de apontar para `.venv\Scripts\pytest` quando o `.venv` existe localmente.
- **Solução Proposta**: Atualizar `stack_detector.py` para inspecionar se a pasta `.venv` existe no root. Em caso afirmativo no Windows, sugerir `.venv\Scripts\<tool>` ou `.venv/bin/<tool>` em sistemas Unix/macOS.
- **Benefícios Esperados**: Execução determinística dos testes e ferramentas de qualidade sem necessidade de ativação manual do virtualenv.
- **Componentes Afetados**: `.agents/skills/corp-pipeline/scripts/stack_detector.py`.
- **Complexidade**: Baixa (10-15 linhas de código).
- **Riscos**: Mínimos.
- **Critérios de Aceite**: `stack_detector.py` retorna caminhos do virtualenv quando detectado; testes unitários cobrem o comportamento.

---

### 🔹 IMP-0002: Circuit Breaker e Reconexão com Backoff no `RemoteMCPSSEClient`
- **Categoria**: `RELIABILITY` | `CAPABILITY`
- **Status**: `VERIFIED`
- **Data de Descoberta**: 2026-11-19
- **Problema / Limitação Atual**: O cliente SSE para MCP (`RemoteMCPSSEClient`) trata desconexões imediatas, mas não possui um padrão de circuit breaker integrado com retentativas automáticas e backoff exponencial quando o endpoint remoto fica intermitente.
- **Solução Proposta**: Implementar padrão Circuit Breaker com três estados (`CLOSED`, `OPEN`, `HALF_OPEN`) e política configurável de reconexão no cliente SSE.
- **Benefícios Esperados**: Resiliência contra flutuações de rede corporativa e proteção contra sobrecarga em endpoints MCP degradados.
- **Componentes Afetados**: `src/corporate_engineer/mcp/client.py`, `tests/test_mcp_client.py`.
- **Complexidade**: Média (estimado: 60-80 linhas com PBT).
- **Riscos**: Complexidade de concorrência em streaming.
- **Critérios de Aceite**: Suíte de testes com simulação de timeout, transição de estados do circuit breaker e 100% dos testes verdes.

---

### 🔹 IMP-0003: Script de Hook `SessionStart` com Injeção de Contexto Corp-Pipeline
- **Categoria**: `AUTOMATION` | `ARCHITECTURE`
- **Status**: `VERIFIED`
- **Data de Descoberta**: 2026-11-19
- **Problema / Limitação Atual**: Antigravity suporta `SessionStart` em `hooks.json`, mas atualmente não havia nenhum hook configurado para alertar a sessão sobre o estado do projeto e o orquestrador Corp-Pipeline ativo.
- **Solução Proposta**: Implementar `.agents/hooks.json` apontando para um script Python em `.agents/orchestration/hooks/session_start.py` que lê o `state.md`, valida a saúde inicial e injeta a mensagem inicial no formato oficial protojson de Antigravity.
- **Benefícios Esperados**: Inicialização consistente e imediata em qualquer nova conversa sem intervenção do usuário.
- **Componentes Afetados**: `.agents/hooks.json`, `.agents/orchestration/hooks/session_start.py`.
- **Complexidade**: Baixa.
- **Riscos**: Saída inválida se o script emitir texto solto. Deve emitir exclusivamente JSON válido no stdout.
- **Critérios de Aceite**: Execução do script com payload de entrada mockado produz JSON estritamente em conformidade com a especificação de hooks do Antigravity.

---

### 🔹 IMP-0004: Cache de Indexação AST Baseado em Hash SHA-256 de Conteúdo
- **Categoria**: `EFFICIENCY` | `PERFORMANCE`
- **Status**: `VERIFIED`
- **Data de Descoberta**: 2026-11-19
- **Problema / Limitação Atual**: O indexador AST (`ASTCodebaseIndexer`) re-analisa todos os arquivos `.py` a cada execução de `corporate-engineer index`, mesmo quando os arquivos não foram modificados.
- **Solução Proposta**: Integrar o padrão `content-hash-cache-pattern`, armazenando os nós AST indexados indexados por SHA-256 do arquivo fonte em arquivo `.cache/ast_index.json`.
- **Benefícios Esperados**: Redução de até 90% no tempo de reindexação em repositórios grandes.
- **Componentes Afetados**: `src/corporate_engineer/rag/ast_indexer.py`.
- **Complexidade**: Média.
- **Riscos**: Invalidação incorreta de cache em mudanças de sintaxe.
- **Critérios de Aceite**: Testes com Hypothesis garantem que o resultado com e sem cache é semanticamente idêntico.

---

### 🔹 IMP-0005: Exportação de Diagramas Mermaid Dinâmicos a partir da CLI `dag`
- **Categoria**: `CAPABILITY`
- **Status**: `VERIFIED`
- **Data de Descoberta**: 2026-11-19
- **Problema / Limitação Atual**: O comando `corporate-engineer dag` gera tabelas de texto ou JSON dos nós e transições, mas não gera diagramas visuais legíveis para documentação ou PRs.
- **Solução Proposta**: Adicionar flag `--mermaid` ao comando `dag` que produz uma string `flowchart TD` dos estados da FSM e dependências de tarefas.
- **Benefícios Esperados**: Visualização instantânea da topologia do grafo de engenharia e fácil inclusão em ADRs e relatórios.
- **Componentes Afetados**: `src/corporate_engineer/cli.py`, `src/corporate_engineer/orchestrator/graph.py`.
- **Complexidade**: Baixa.
- **Riscos**: Mínimos.
- **Critérios de Aceite**: Flag `--mermaid` gera código Mermaid válido testado via pytest.

---

### 🔹 IMP-0006: Motor Nativo de Mutation Testing via AST para Validação de Testes AI
- **Categoria**: `QUALITY` | `RELIABILITY`
- **Status**: `VERIFIED`
- **Data de Descoberta**: 2026-11-20
- **Problema / Limitação Atual**: O pipeline avalia cobertura de código em linhas (`pytest-cov`), mas não valida a assertividade real dos testes contra bugs lógicos. Testes gerados por IA correm o risco de passarem com 100% de cobertura mesmo quando há regressões de lógica sutis.
- **Solução Proposta**: Implementar motor nativo de Mutation Testing via manipulação de AST (`src/corporate_engineer/quality/mutation.py`), integrando mutadores de operadores relacionais, booleanos e retornos. Adicionar flag `--mutation` ao subcomando `corporate-engineer audit` para calcular e reportar o Mutation Score (% de mutantes mortos pela suíte de testes).
- **Benefícios Esperados**: Certificação objetiva de que a suíte de testes do repositório é robusta e resistente contra falhas lógicas e testes superficiais.
- **Componentes Afetados**: `src/corporate_engineer/quality/mutation.py`, `src/corporate_engineer/cli.py`, `tests/test_mutation.py`.
- **Complexidade**: Média (M).
- **Riscos**: Tempo excessivo de execução se mutantes não forem testados de forma seletiva e isolada.
- **Critérios de Aceite**: Motor gera mutantes sintáticos válidos, calcula taxa de mutantes mortos e sobrevive a auditoria pre-flight com 100% dos testes verdes.

---

### 🔹 IMP-0007: Evaluation-Driven Development (EDD) & Scorecard Semântico
- **Categoria**: `GOVERNANCE` | `QUALITY`
- **Status**: `VERIFIED`
- **Data de Descoberta**: 2026-11-20
- **Problema / Limitação Atual**: Não há comando ou módulo CLI para emitir um scorecard holístico da saúde do código (imutabilidade, tipagem Pydantic, complexidade ciclomática, ausência de code smells corporativos).
- **Solução Proposta**: Criar o comando `corporate-engineer eval` e módulo `src/corporate_engineer/eval/` que executa avaliações semânticas estáticas e emite uma pontuação de 0 a 100 com scorecard em 5 eixos.
- **Benefícios Esperados**: Observabilidade imediata da saúde da base de código contra degradação por agentes autônomos.
- **Componentes Afetados**: `src/corporate_engineer/eval/`, `src/corporate_engineer/cli.py`.
- **Complexidade**: Média (M).
- **Riscos**: Falsos positivos em regras heurísticas de estilo se os limites não forem calibrados.
- **Critérios de Aceite**: Comando `eval` gera scorecard JSON/tabular detalhando conformidade com os 5 eixos.

---

### 🔹 IMP-0008: Code GraphRAG & Análise de Blast Radius / Impacto de Mudanças
- **Categoria**: `EFFICIENCY` | `CAPABILITY`
- **Status**: `VERIFIED`
- **Data de Descoberta**: 2026-11-20
- **Problema / Limitação Atual**: O indexador AST atual mapeia classes e métodos por arquivo, mas não calcula o grafo de impacto ("se a função X mudar, quais arquivos e testes são diretamente afetados?").
- **Solução Proposta**: Adicionar motor de cálculo de **Blast Radius / Impact Analysis** ao indexador AST e flag `index --impact-of <arquivo/função>`.
- **Benefícios Esperados**: Permite que o pipeline execute cirurgicamente apenas os testes afetados por uma mudança, acelerando o ciclo TDD.
- **Componentes Afetados**: `src/corporate_engineer/rag/ast_indexer.py`, `src/corporate_engineer/cli.py`.
- **Complexidade**: Média (M).
- **Riscos**: Chamadas dinâmicas (ex.: `getattr`) podem não ser detectadas via AST estático.
- **Critérios de Aceite**: Identificação precisa de símbolos dependentes com testes demonstrando acurácia no grafo.

---

### 🔹 IMP-0009: OpenTelemetry Agent Tracing & Span Telemetry (OTel LLMOps)
- **Categoria**: `OBSERVABILITY` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `PR-CORP-007.md`, `ADR-007`)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limitação Atual**: A execução de DAGs, nós de agentes e ferramentas MCP não gera traces de telemetria estruturados compatíveis com OpenTelemetry, dificultando a análise de gargalos de latência, contagem de tokens consumidos e diagnóstico de bugs distribuídos.
- **Solução Proposta**: Implementar módulo `src/corporate_engineer/telemetry/` com `AgentTracer` gerando spans padronizados (`trace_id`, `span_id`, latência, contagem de tokens, prompt/completion payload, status de erro) e exportadores locais para JSON e coletores OTel.
- **Benefícios Esperados**: Observabilidade de nível sênior em produção para mitigar o "observability gap" em sistemas multi-agentes.
- **Componentes Afetados**: `src/corporate_engineer/telemetry/`, `src/corporate_engineer/orchestrator/graph.py`, `src/corporate_engineer/mcp/client.py`.
- **Complexidade**: Média (M).
- **Riscos**: Overhead de serialização se não for mantido assíncrono.
- **Critérios de Aceite**: Spans gerados para cada nó do grafo com validação de formato e testes unitários.

---

### 🔹 IMP-0010: Surgical TDD Runner Integrado ao Git Diff & Blast Radius
- **Categoria**: `EFFICIENCY` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `PR-CORP-008.md`, `ADR-008`)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limitação Atual**: O desenvolvedor ou agente precisa rodar `corporate-engineer blast-radius` manualmente e em seguida copiar o comando de teste para validar mudanças no código.
- **Solução Proposta**: Criar o subcomando `corporate-engineer test-surgical` que inspeciona o `git diff` contra a branch base (ex.: `main`), calcula automaticamente o blast radius dos símbolos/arquivos alterados e executa cirurgicamente apenas os testes afetados.
- **Benefícios Esperados**: Redução de até 80% no tempo de ciclo do loop TDD em repositórios grandes.
- **Componentes Afetados**: `src/corporate_engineer/cli.py`, `src/corporate_engineer/rag/impact.py`.
- **Complexidade**: Baixa-Média (S-M).
- **Riscos**: Mudanças puramente dinâmicas podem exigir fallback para execução completa da suíte.
- **Critérios de Aceite**: `test-surgical` detecta alterações locais não commitadas ou no diff da branch e executa os testes afetados retornando código 0 ou 1.

---

### 🔹 IMP-0011: MCP Enterprise Hub & Tool Multiplexer (.mcp.json pools)
- **Categoria**: `INTEGRATION` | `CAPABILITY`
- **Status**: `VERIFIED` (Ref: `PR-CORP-011.md`, `ADR-011`)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limitação Atual**: O cliente MCP atual (`LocalMCPToolAdapter` e `RemoteMCPSSEClient`) gerencia um servidor isolado por vez via CLI ou parâmetros pontuais. Não há suporte para carregar arquivos de configuração como `.mcp.json` e orquestrar múltiplos servidores corporativos simultaneamente (ex.: GitHub, Jira, Postgres, Sentry).
- **Solução Proposta**: Criar `MCPEnterpriseHub` que lê arquivos `.mcp.json`, instancia pools de conexões stdio/SSE com circuit breakers individuais e oferece um namespace unificado de ferramentas (`github.create_pr`, `postgres.query`, `jira.get_issue`).
- **Benefícios Esperados**: Transforma o framework em uma plataforma unificada de consumo MCP enterprise.
- **Componentes Afetados**: `src/corporate_engineer/mcp/hub.py`, `src/corporate_engineer/cli.py`.
- **Complexidade**: Média (M).
- **Riscos**: Gerenciamento de ciclo de vida de múltiplos subprocessos em sistemas Windows.
- **Critérios de Aceite**: Carregamento de configuração multi-servidor com resolução de ferramentas e isolamento de falhas.

---

### 🔹 IMP-0012: AST Auto-Refactor & Self-Healing Fixer (Auto-Remediação)
- **Categoria**: `AUTOMATION` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `PR-CORP-012.md`, `ADR-012`)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limitação Atual**: Quando os subcomandos `eval` (scorecard semântico) ou `audit` detectam violações estruturais (ex.: métodos `__init__` sem `-> None`, ausência de tipos em retornos evidentes, variáveis globais indevidas), a correção necessita de intervenção manual.
- **Solução Proposta**: Adicionar o comando `corporate-engineer fix --auto` que utiliza `ast.NodeTransformer` para aplicar correções seguras e cirúrgicas sem introduzir regressões.
- **Benefícios Esperados**: Aumento autônomo na pontuação do scorecard semântico sem atrito manual.
- **Componentes Afetados**: `src/corporate_engineer/eval/fixer.py`, `src/corporate_engineer/cli.py`.
- **Complexidade**: Média-Alta (M-L).
- **Riscos**: Risco de alterar semântica do código se transformações não forem estritamente conservadoras.
- **Critérios de Aceite**: Transformações aplicadas são validadas por re-execução da suíte de testes existente.

---

### 🔹 IMP-0013: Open-Source System-One Decision Engine (Outlines / Local SLM)
- **Categoria**: `EFFICIENCY` | `ARCHITECTURE` | `PRIVACY`
- **Status**: `VERIFIED` (Ref: `PR-CORP-009.md`, `ADR-009`)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limitação Atual**: Decisões categóricas de alta frequência (como roteamento de subagentes na DAG, triagem de risco de mudanças para o Surgical Runner e validação semântica de regras como imutabilidade) atualmente ou dependem de casamento heurístico simples ou exigiriam invocar LLMs generativos pesados (System Two). Isso gera latência indesejada, alto custo de tokens, risco de parsing de JSON e dependência de APIs proprietárias fechadas (como Jev/TypeSafe AI).
- **Solução Proposta**: Implementar um motor corporativo desacoplado de decisões rápidas (System One) baseado em tecnologias open-source:
  1. *Constrained Logits Decoding*: via biblioteca `outlines` com SLMs locais leves (ex.: `Qwen/Qwen2.5-0.5B-Instruct` ou `SmolLM2-360M`) para saídas Pydantic v2 estritas com 0% de erro de schema.
  2. *Calibração Probabilística por NLI*: via modelos compactos de inferência de linguagem natural (ex.: `ModernBERT` ou `DeBERTa-v3` via ONNX Runtime) para probabilidades contínuas (equivalente a `noul`/Yes-No).
  3. *Arquitetura Modular com Graceful Fallback*: fallback automático para `HeuristicDecisionEngine` se dependências pesadas ou pesos locais não estiverem instalados.
- **Benefícios Esperados**: Despacho de subagentes e decisões em sub-50ms no localhost, conformidade total de privacidade e dados corporativos (zero envio externo), 100% de precisão de schema e ausência de custos de API.
- **Componentes Afetados**: `src/corporate_engineer/system_one/`, `src/corporate_engineer/orchestrator/`, `src/corporate_engineer/quality/`, `src/corporate_engineer/models.py`, `src/corporate_engineer/cli.py`.
- **Complexidade**: Média (M).
- **Riscos**: Tamanho de dependências e tempo de download inicial de modelos locais. Mitigação: empacotamento opcional (`.[system-one]`), lazy-loading e fallback heurístico nativo.
- **Critérios de Aceite**: Contratos Pydantic v2 para `DecisionChoice`, `DecisionScore` e `DecisionNoul`; interface abstrata `SystemOneEngine` com implementação concreta e fallback estático; suíte de testes com 100% de isolamento e zero chamadas de rede externas.

---

### 🔹 IMP-0014: Free System-One SLM Fine-Tuning Pipeline & Universal Framework Injection
- **Categoria**: `EFFICIENCY` | `ARCHITECTURE` | `AI-ENGINEERING`
- **Status**: `VERIFIED` (Ref: `PR-CORP-010.md`, `ADR-010`)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limitação Atual**: O motor `SystemOne` introduzido em `IMP-0013` provou o valor de decisões reflexivas ultrarrápidas, mas opera apenas em um subconjunto de pontos de decisão (roteamento de agente e risco geral de diff). Além disso, não existia um pipeline padronizado, reprodutível e 100% gratuito para sintetizar datasets de domínio do framework e treinar/otimizar SLMs compactos (0.5B / 360M) via LoRA/PEFT e exportar para ONNX Int8.
- **Solução Proposta**:
  1. *Gerador de Dataset Sintético Corporativo (`system_one/dataset.py`)*: Extrai e sintetiza amostras tipadas Pydantic v2 cobrindo roteamento de subagentes, avaliação de risco de diffs, seleção de commit types e descarte de nós da DAG, exportando para formato compatível com Hugging Face / SFTTrainer.
  2. *Pipeline de Fine-Tuning & Exportação Gratuita (`system_one/trainer.py` e recipe Colab/local)*: Harness de treinamento baseado em LoRA/PEFT projetado para execução a custo zero no Google Colab T4 / Kaggle / CPU local com exportação para ONNX Runtime Int8.
  3. *Injeção Universal do System One*: Plugar o motor System One em:
     - `orchestrator/graph.py`: Pular nós dinamicamente (`should_skip_node`) e triagem de falhas (`triage_node_failure`).
     - `quality/surgical_runner.py`: Avaliação de expansão do escopo de testes para integração (`evaluate_scope_expansion`).
     - `git_utils.py`: Classificação automática de tipo de commit convencional a partir do diff (`classify_commit_type`).
     - `rag/impact.py`: Filtro e poda de contexto para redução de tokens do Sistema 2 (`prune_context`).
  4. *CLI Corporativa*: Extensão do subcomando `corporate-engineer decide` e novo subcomando `corporate-engineer dataset`.
- **Benefícios Esperados**: Redução de mais de 70% no consumo de tokens do Sistema 2, decisões determinísticas em sub-5ms em todo o ciclo de engenharia e autonomia cognitiva local a custo financeiro zero.
- **Componentes Afetados**: `src/corporate_engineer/system_one/`, `src/corporate_engineer/orchestrator/`, `src/corporate_engineer/quality/`, `src/corporate_engineer/rag/`, `src/corporate_engineer/git_utils.py`, `src/corporate_engineer/models.py`, `src/corporate_engineer/cli.py`.
- **Complexidade**: Média (M).
- **Riscos**: Dependências opcionais pesadas no ambiente corporativo padrão. Mitigação: arquitetura pura desacoplada, fallback heurístico nativo e receitas standalone para Colab.
- **Critérios de Aceite**: Modelos Pydantic v2 tipados (`TrainingSample`, `DatasetReport`), gerador de dataset funcional com exportação JSONL, métodos de integração nos módulos do framework, receita de fine-tuning gratuita e 100% dos testes passando com 0 erros de linter e tipagem.

---

### 🔹 IMP-0015: Autonomous Benchmark & Eval Harness (Heuristic vs Outlines vs ONNX)
- **Categoria**: `QUALITY` | `EFFICIENCY` | `OBSERVABILITY`
- **Status**: `VERIFIED` (Ref: `PR-CORP-015.md`, `ADR-015`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limitação Atual**: Com três motores de decisão disponíveis no framework (`HeuristicDecisionEngine`, `OutlinesDecisionEngine` e `ONNXNLIDecisionEngine`), não existe um comando ou módulo padronizado de benchmark que compare quantitativamente e empiricamente a acurácia, latência (P50/P95/P99), throughput (RPS) e consumo de recursos entre eles no dataset de domínio.
- **Solução Proposta**:
  1. *Modelos DTO Pydantic v2 (`models.py`)*: `EngineLatencyStats`, `EngineBenchmarkResult`, `BenchmarkReport` com validação estrita.
  2. *Motor de Benchmark (`system_one/benchmark.py`)*: `SystemOneBenchmark` que executa baterias de testes em lote e isolados com temporização de alta precisão (`time.perf_counter`), cálculo estatístico de percentis e avaliação de acurácia contra outputs esperados.
  3. *CLI Corporativa (`cli.py`)*: Subcomando `corporate-engineer benchmark` suportando `--dataset`, `--engines`, `--iterations`, `--max-samples`, `--format [text|json|markdown]` e `--output`.
  4. *Recomendações Automáticas*: Geração de scorecard comparativo destacando o motor vencedor em latência e acurácia.
- **Benefícios Esperados**: Evidências científicas e reprodutíveis para guiar decisões de roteamento e dimensionamento de infraestrutura em produção.
- **Componentes Afetados**: `src/corporate_engineer/models.py`, `src/corporate_engineer/system_one/benchmark.py`, `src/corporate_engineer/cli.py`, `tests/test_system_one_benchmark.py`.
- **Complexidade**: Média (M).
- **Riscos**: Variação de latência em ambientes sem GPU ou com carga concorrente de CPU. Mitigação: fases de aquecimento (*warmup*) e múltiplas iterações com percentis P50/P95.
- **Critérios de Aceite**: Módulo de benchmark funcional, subcomando CLI registrado, relatórios text/json/markdown válidos, 100% dos testes unitários passando e aprovação no Pre-Flight.

---

### 🔹 IMP-0016: Multi-Agent Swarm Coordinator via MCP Hub
- **Categoria**: `ORCHESTRATION` | `INTEGRATION` | `CAPABILITY`
- **Status**: `VERIFIED` (Ref: `PR-CORP-016.md`, `ADR-016`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limitação Atual**: O framework dispõe de um catálogo canônico de 8 subagentes (`architect`, `tdd-guide`, `code-reviewer`, `python-reviewer`, `security-reviewer`, etc.) e do `MCPEnterpriseHub` (IMP-0011) com circuit breakers e poda semântica. No entanto, a execução multi-agente ainda ocorre de modo sequencial ou em tarefas isoladas na DAG. Não há um **Swarm Coordinator** nativo que despache sub-tarefas especializadas em paralelo (Fan-Out/Fan-In), injete dinamicamente apenas o subset de ferramentas MCP apropriado para cada subagente com circuit breaker individual, e agregue pareceres para formação de consenso (ex.: revisão tripartite entre arquitetura, segurança e código).
- **Solução Proposta**:
  1. *Modelos DTO Pydantic v2 (`models.py`)*: `SwarmMember`, `SwarmTaskResult`, `SwarmGoalReport`.
  2. *Motor Swarm Coordinator (`orchestrator/swarm.py`)*:
     - `SwarmCoordinator` integrado ao `MCPEnterpriseHub` e ao `SystemOneRouter`.
     - Despacho paralelo concorrente (ThreadPool/Async) com barreira de sincronização (*join*) e agregação de consenso.
     - Poda seletiva de ferramentas MCP por papel do subagente (`prune_tools_for_prompt`).
     - Isolamento de falhas por Circuit Breaker individual por ferramenta/servidor.
  3. *CLI Corporativa (`cli.py`)*: Subcomando `corporate-engineer swarm` com modos `run` (Fan-Out/Fan-In para metas distribuídas) e `consensus` (revisão multi-agente concorrente com votação).
- **Benefícios Esperados**: Execução distribuída de alta velocidade para tarefas complexas de engenharia, redução de gargalos sequenciais e governança coletiva multi-perspectiva com ferramentas seguras.
- **Componentes Afetados**: `src/corporate_engineer/models.py`, `src/corporate_engineer/orchestrator/swarm.py`, `src/corporate_engineer/cli.py`, `tests/test_swarm_coordinator.py`.
- **Complexidade**: Média-Alta (M-L).
- **Riscos**: Concorrência de subprocessos stdio de ferramentas MCP no Windows. Mitigação: isolamento por membro do swarm e fallback seguro com circuit breaker.
- **Critérios de Aceite**: `SwarmCoordinator` despacha tarefas concorrentes, injeta ferramentas MCP com circuit breaker, agrega consenso e atinge 100% de testes passando e aprovação no Pre-Flight.

---

### 🔹 IMP-0018: Context-Aware Metaprompt Engine & Prompt Refiner
- **Categoria**: `INTELLIGENCE` | `ORCHESTRATION` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-018`, `PR-CORP-018.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limitação Atual**: O pipeline do framework depende da qualidade e clareza do prompt inicial do usuário. Prompts informais ou sucintos (ex.: "adicione timeout no mcp") levam a desvios de escopo, ambiguidades nos testes TDD e sobrecarga na fase de perguntas investigativas do `/grill-me_v2`. Não havia uma camada formal de pré-processamento para transformar o input humano em um metaprompt técnico ancorado no contexto real do repositório (AST, domínios e contratos).
- **Solução Proposta**:
  1. *Modelos DTO Pydantic v2 (`models.py`)*: `RevisedPromptSpec` com requisitos funcionais, não-funcionais corporativos, módulos afetados, restrições out-of-scope, cenários TDD e score de confiança.
  2. *Motor Context-Aware Refiner (`prompt/refiner.py`)*:
     - Detecção léxica de domínios corporativos (`mcp`, `orchestrator`, `quality`, `rag`, `system_one`, `cli`).
     - Fast-Path Bypass determinístico para comandos operacionais (`pytest`, `git status`, `/preflight`).
     - Síntese de metaprompt técnico em Markdown para alimentar o orquestrador e subagentes.
  3. *CLI Corporativa (`cli.py`)*: Subcomando `corporate-engineer prompt refine <prompt>` com flags `--bypass-gate`, `--format [text|json|markdown]`, `--workspace` e `--output`.
- **Benefícios Esperados**: Redução de ambiguidades na entrada do pipeline, delimitação precisa de escopo, geração antecipada de casos de teste TDD e transparência via preview de refinamento.
- **Componentes Afetados**: `src/corporate_engineer/models.py`, `src/corporate_engineer/prompt/`, `src/corporate_engineer/cli.py`, `tests/test_metaprompt_engine.py`.
- **Complexidade**: Média (M).
- **Riscos**: Reescritas desnecessárias em comandos simples. Mitigação: Fast-Path Bypass automático para comandos operacionais e queries curtas.
- **Critérios de Aceite**: `ContextAwarePromptRefiner` funcional com suporte a bypass e enriquecimento, subcomando CLI registrado, 100% dos testes unitários passando e aprovação no Pre-Flight.

---

### 🔹 IMP-0017: GitHub Actions Workflow de Auto-Remediação em PRs (`self-heal.yml`)
- **Categoria**: `AUTOMATION` | `QUALITY` | `CI/CD`
- **Status**: `VERIFIED` (Ref: `ADR-017`, `PR-CORP-017.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limitação Atual**: O framework dispõe do motor `ASTSelfHealingFixer` (`src/corporate_engineer/eval/fixer.py`) e do subcomando `corporate-engineer fix --auto`, capazes de corrigir automaticamente violações estruturais comuns (`__init__ -> None`, mutabilidade em defaults, limpeza de declarações `pass` redundantes). Contudo, essa capacidade só é executada se o desenvolvedor rodar o comando localmente. Em Pull Requests abertos no GitHub, essas falhas podem quebrar o CI ou degradar a qualidade do código caso passem desapercebidas.
- **Solução Proposta**:
  1. *Workflow de CI (`.github/workflows/self-heal.yml`)*: Acionado em eventos `pull_request` (`opened`, `synchronize`, `reopened`).
  2. *Etapas de Execução*:
     - Checkout do repositório no branch do PR (`ref: ${{ github.head_ref }}`).
     - Setup do ambiente Python e instalação de dependências mínimas.
     - Execução de `corporate-engineer fix --auto --path src/`.
     - Verificação de diffs locais via `git status --porcelain`.
     - Se houver alterações aplicadas, commit e push automáticos no branch do PR (`chore(self-heal): apply automated AST fixes`).
     - Execução da auditoria de qualidade `corporate-engineer audit --strict` com verificação estrita.
  3. *Script / Módulo Auxiliar & Testes*: Testes automatizados em `tests/test_self_heal_workflow.py` validando sintaxe YAML do workflow, conformidade de segurança e integração com a suíte de testes.
- **Benefícios Esperados**: Manutenção contínua e autônoma da qualidade da base de código sem exigir esforço manual de revisão em detalhes sintáticos triviais.
- **Componentes Afetados**: `.github/workflows/self-heal.yml`, `tests/test_self_heal_workflow.py`.
- **Complexidade**: Baixa-Média (S-M).
- **Riscos**: Loops de trigger caso o commit do bot dispare o workflow novamente. Mitigação: usar `[skip ci]` ou token padrão `GITHUB_TOKEN` que por padrão não re-dispara workflows.
- **Critérios de Aceite**: Workflow `.github/workflows/self-heal.yml` sintaticamente válido, testado via suite automatizada, com mitigação de loops e aprovação no Pre-Flight.

---

### 🔹 IMP-0019: Autonomous End-to-End Engineering Runner & Dogfooding Pipeline (`cli run`)
- **Categoria**: `ORCHESTRATION` | `CAPABILITY` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-019`, `PR-CORP-019.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limitação Atual**: O framework dispõe da máquina de estados finitos (`AutonomousEngineeringGraph`), motor de refinamento contextual (`ContextAwarePromptRefiner`), auto-remediação de AST (`ASTSelfHealingFixer`), portão de qualidade (`QualityGateRunner`) e telemetria OpenTelemetry. Contudo, o subcomando `corporate-engineer run` apenas inicializava o grafo e imprimia o estado inicial, sem conduzir a execução autônoma completa das 5 fases de engenharia (`PLANNING` -> `TDD` -> `IMPLEMENT` -> `AUDIT` -> `DELIVER`), sem salvar checkpoints em cada transição e sem gerar relatório consolidado de entrega (`RunExecutionReport`).
- **Solução Proposta**:
  1. *Modelos DTO Pydantic v2 (`models.py`)*: `RunExecutionReport` com status, fase final, iterações, checkpoints gerados, plano refinado, arquivos de teste, contagem de alterações, status de auditoria, duração e suporte a `--dry-run`.
  2. *Motor de Execução de Ciclo de Vida Completo (`orchestrator/graph.py`)*:
     - Método `run_pipeline(dry_run=False, auto_deliver=True, strict_audit=True) -> RunExecutionReport`.
     - Fase `PLANNING`: refinamento contextual com ancoragem semântica via `ContextAwarePromptRefiner`, avanço de fase e checkpoint.
     - Fase `TDD`: identificação/execução cirúrgica de cenários de teste, avanço de fase e checkpoint.
     - Fase `IMPLEMENT`: execução de auto-remediação de AST ou registro de diffs, avanço de fase e checkpoint.
     - Fase `AUDIT`: execução de secret scan e verificação estrita via `QualityGateRunner`. Se aprovado, transição para `DELIVER`; se reprovado, transição e triagem de falhas.
     - Fase `DELIVER`: fechamento com spans de rastreamento OpenTelemetry e exportação do relatório.
  3. *CLI Corporativa (`cli.py`)*: Subcomando `corporate-engineer run` atualizado com suporte a `--dry-run`, `--strict-audit`, `--format [text|json|markdown]` e `--output`.
- **Benefícios Esperados**: Capacidade real de dogfooding end-to-end do framework em repositórios corporativos, rastreabilidade determinística por checkpoints e relatórios executivos estruturados.
- **Componentes Afetados**: `src/corporate_engineer/models.py`, `src/corporate_engineer/orchestrator/graph.py`, `src/corporate_engineer/cli.py`, `tests/test_autonomous_runner.py`.
- **Complexidade**: Média (M).
- **Riscos**: Execução indevida de alterações no código em modo dogfooding. Mitigação: flag `--dry-run` para simulação segura e idempotente sem mutações de arquivos de código.
- **Critérios de Aceite**: Suíte de testes automatizados com cobertura do ciclo completo, suporte a `--dry-run`, geração de checkpoints válidos, aprovação no Pre-Flight e relatório de execução emitido com sucesso.

---

### 🔹 IMP-0020: Blindagem de Concorrência & Thread-Safety no Swarm e Tracer (RLock & ContextVars)
- **Categoria**: `RELIABILITY` | `OBSERVABILITY` | `ORCHESTRATION`
- **Status**: `VERIFIED` (Ref: `ADR-021`, `PR-CORP-020.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limitação Atual**:
  1. No `SwarmCoordinator` (`src/corporate_engineer/orchestrator/swarm.py:93-119`), o status dos membros (`member.status = "WORKING" / "COMPLETED"`) é mutado concorrentemente em threads do `ThreadPoolExecutor` sem controle de concorrência ou sincronização, gerando potenciais *race conditions*.
  2. No `AgentTracer` (`src/corporate_engineer/telemetry/tracer.py:42-43`), a pilha de spans ativos `_active_stack` e a lista `spans` não são thread-safe. Quando múltiplos nós paralelos no DAG ou tarefas concorrentes compartilham o mesmo tracer, a manipulação de spans pode colidir. Além disso, em `export_trace` (L131-L141), se um span possuir tanto `tokens` quanto `gen_ai.usage.total_tokens`, os tokens são somados em duplicidade.
  3. No `CircuitBreaker` (`src/corporate_engineer/mcp/circuit_breaker.py:48-55`), as transições de estado (`OPEN`, `HALF_OPEN`) não possuem locks de thread.
- **Solução Proposta**:
  1. *Swarm Imutável*: Tratar `SwarmMember` como DTO Pydantic imutável (`member.model_copy(update={"status": ...})`) e proteger acessos ao hub com `threading.Lock`.
  2. *Tracer Context-Aware*: Proteger manipuladores de spans com `threading.RLock()` ou `contextvars.ContextVar` para pilhas isoladas por contexto/thread. Corrigir cálculo de métricas em `export_trace` com ordem de precedência explícita (`gen_ai.usage.total_tokens` prioritário com break).
  3. *Circuit Breaker*: Adicionar `threading.RLock()` para proteger `record_success`, `record_failure`, `can_execute` e `state`.
- **Benefícios Esperados**: Execução concorrente 100% thread-safe sem corrupção de estado interno, isolamento real entre threads no Swarm/DAG e métricas precisas de consumo de tokens OTel.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/swarm.py`, `src/corporate_engineer/telemetry/tracer.py`, `src/corporate_engineer/mcp/circuit_breaker.py`, `tests/test_swarm_coordinator.py`, `tests/test_tracer.py`.
- **Complexidade**: Média (M).
- **Riscos**: Mínimos, desde que os locks sejam reentrantes (`RLock`) evitando deadlocks.
- **Critérios de Aceite**: Testes com concorrência paralela sob carga passando sem race conditions e verificação estrita de contagem única de tokens no tracer.

---

### 🔹 IMP-0021: Isolamento Atômico do Motor de Testes de Mutação (Safe Sandbox & Atomic Reversion)
- **Categoria**: `QUALITY` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-022`, `PR-CORP-021.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limitação Atual**: O motor `MutationTestingEngine` (`src/corporate_engineer/quality/mutation.py:198-257`) sobrescreve diretamente os arquivos de código-fonte no disco (`target_path.write_text(mutated_code)`). Caso o processo seja interrompido abruptamente (SIGINT/Ctrl+C, timeout, queda de energia ou crash do pytest), o código de produção permanece mutado/corrompido no disco sem reversão automática.
- **Solução Proposta**:
  1. Implementar mecanismo de sandbox atômico via `tempfile.TemporaryDirectory` ou context manager com garantia de backup (`.bak`) e reversão atômica em bloco `try/finally`.
  2. Registrar e capturar sinais de SO (`signal.SIGINT`, `signal.SIGTERM`) durante a execução de mutações para garantir reversão imediata antes do encerramento do processo.
  3. No `_SingleNodeMutator`, evitar dessincronização de contagem de nós em geradores/comprehensions e capturar erros de sintaxe com logging explícito em vez de engolir exceções.
- **Benefícios Esperados**: Blindagem contra corrupção acidental do repositório durante testes de mutação e maior confiabilidade no cálculo do Mutation Score.
- **Componentes Afetados**: `src/corporate_engineer/quality/mutation.py`, `tests/test_mutation_testing.py`.
- **Complexidade**: Média (M).
- **Riscos**: Overhead de I/O em disco ao criar cópias temporárias. Mitigação: usar cópia atômica em memória ou backup localizado pontual.
- **Critérios de Aceite**: Simulação de interrupção abrupta comprova reversão 100% confiável do código original.

---

### 🔹 IMP-0022: Tratamento Robusto de Timeouts Git e Eliminação de Erros Silenciosos no Pre-Flight
- **Categoria**: `RELIABILITY` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-024`, `PR-CORP-022.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limitação Atual**:
  1. Em `src/corporate_engineer/git_utils.py:107, 122, 157`, comandos como `git ls-remote` e `git push` usam timeouts agressivos de 2s-3s e capturam genericamente `(OSError, subprocess.SubprocessError): return False`. Em caso de latência de rede, VPN ou autenticação pendente, a falha é mascarada como "branch não existe" ou "push falhou sem motivo".
  2. Em `src/corporate_engineer/quality/surgical_runner.py:48, 71`, comandos `git status` e `git diff` falham silenciosamente com `pass` em caso de erro, gerando lista vazia de arquivos e abortando testes cirúrgicos sem aviso.
  3. Em `src/corporate_engineer/quality/gate.py:65-73`, `subprocess.run(actual_cmd, shell=True)` usa interpolação de string e timeout hardcoded de 120s.
- **Solução Proposta**:
  1. Capturar explicitamente `subprocess.TimeoutExpired` em `git_utils.py`, emitindo logs com `logger.warning` / `logger.error` e mensagens de erro estruturadas.
  2. Permitir configuração de timeout ajustável para operações remotas (ex: 15s padrão).
  3. No `surgical_runner.py`, emitir aviso ou erro claro quando `git status`/`diff` falhar (ex: `.git/index.lock` presente).
  4. No `gate.py`, migrar para `shell=False` com lista de argumentos e timeout configurável.
- **Benefícios Esperados**: Diagnósticos transparentes de conectividade Git, eliminação de falsos negativos no pipeline e redução de risco de segurança por shell injection.
- **Componentes Afetados**: `src/corporate_engineer/git_utils.py`, `src/corporate_engineer/quality/surgical_runner.py`, `src/corporate_engineer/quality/gate.py`.
- **Complexidade**: Baixa-Média (S-M).
- **Riscos**: Mínimos.
- **Critérios de Aceite**: Falhas de timeout no git geram logs descritivos; `gate.py` executa via `shell=False`.

---

### 🔹 IMP-0023: Modularização da CLI Corporativa (Decomposição do Monólito de 1661 Linhas)
- **Categoria**: `MAINTAINABILITY` | `ARCHITECTURE`
- **Status**: `VERIFIED` (Ref: `ADR-026`, `PR-CORP-023.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limitação Atual**: O arquivo `src/corporate_engineer/cli.py` atingiu 1661 linhas, concentrando o parsing de argumentos, formatação de saída e execução lógica de mais de 15 subcomandos (`audit`, `index`, `dag`, `mcp`, `eval`, `blast-radius`, `telemetry`, `test-surgical`, `decide`, `dataset`, `fix`, `clean`, `benchmark`, `swarm`, `prompt`, `run`). Isso viola as regras de design corporativo (limite suave de 800 linhas por arquivo), dificulta revisões de código e obriga o uso de imports tardios espalhados pelo arquivo.
- **Solução Proposta**:
  1. Criar o subpacote `src/corporate_engineer/cli/commands/`:
     - `cmd_audit.py`, `cmd_index.py`, `cmd_dag.py`, `cmd_mcp.py`, `cmd_swarm.py`, `cmd_run.py`, etc.
  2. Manter em `src/corporate_engineer/cli.py` (ou `cli/main.py`) apenas o parser central, configuração de subparsers e despacho limpo.
  3. Assegurar compatibilidade retroativa total de todos os subcomandos e argumentos existentes.
- **Benefícios Esperados**: Redução do tamanho do arquivo principal para <200 linhas, alta coesão e baixo acoplamento por subcomando, facilidade para adição de novos comandos sem risco de merge conflicts.
- **Componentes Afetados**: `src/corporate_engineer/cli.py`, `src/corporate_engineer/cli/commands/`, `tests/test_cli.py`.
- **Complexidade**: Média-Alta (M-L).
- **Riscos**: Quebra inadvertida de algum subcomando ou flag. Mitigação: suíte abrangente de testes CLI existentes (`tests/test_cli.py`) executada como gate antes e depois da refatoração.
- **Critérios de Aceite**: CLI decomposta em módulos dedicados, 100% dos testes CLI verdes sem quebra de interface e `cli.py` reduzido para <250 linhas.

---

### 🔹 IMP-0024: Gemini LoRA Modular Pipeline para Motion Graphics & Tool Calling (DarkFactory)
- **Categoria**: `CAPABILITY` | `INTELLIGENCE` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-020`, `PR-CORP-020.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limitação Atual**: O projeto DarkFactory necessitava de modelos capazes de gerar motion graphics de alta fidelidade visual (Remotion, Manim, Blender Python) e chamadas de ferramentas determinísticas para orquestração. O Gemini 3.8 Flash zero-shot genérico apresentava falhas esporádicas de sintaxe e interpolação. Faltava no framework um pipeline de dados especializado em preparar, validar e exportar datasets de fine-tuning (LoRA/PEFT) no formato canônico da Vertex AI.
- **Solução Proposta**:
  1. *Modelos DTO Pydantic v2 (`src/corporate_engineer/models.py`)*:
     - `LoraDomain`: `MOTION_REMOTION`, `MOTION_MANIM`, `MOTION_BLENDER`, `TOOL_CALLING`.
     - `LoraTrainingSample`, `LoraDatasetConfig`, `LoraValidationReport`, `LoraExportResult`.
  2. *Gerador de Datasets Sintéticos (`src/corporate_engineer/lora/generator.py`)*:
     - Geração de templates com estética cyber-industrial da DarkFactory, curvas de mola (*spring mechanics*), interpolações e schemas JSON multi-turn.
  3. *Validador de Sintaxe & AST (`src/corporate_engineer/lora/validator.py`)*:
     - `ast.parse` para Python (Manim e Blender `bpy`), validação estrutural de TSX/JSX para Remotion e validação estrita de JSON Schema para Tool Calling.
  4. *Formatador e Exportador Vertex AI (`src/corporate_engineer/lora/exporter.py`)*:
     - Exportação em JSONL no padrão Google Cloud Vertex AI / AI Studio SFT com Zero-Secret Guard integrado (`[REDACTED_SECRET]`), particionamento determinístico 80/20 train/validation e estimativa de tokens.
  5. *CLI Corporativa (`src/corporate_engineer/cli.py`)*:
     - Subcomando `corporate-engineer lora` com ações `generate`, `validate` e `export`.
- **Benefícios Esperados**: Viabilidade real de especialização modular de LLMs leves (Gemini Flash) para geração de código de motion no nível de modelos de fronteira e orquestração de ferramentas 100% determinística.
- **Componentes Afetados**: `src/corporate_engineer/models.py`, `src/corporate_engineer/lora/`, `src/corporate_engineer/cli.py`, `tests/test_gemini_lora_pipeline.py`.
- **Complexidade**: Média-Alta (M-L).
- **Critérios de Aceite**: 29 testes unitários passando em `tests/test_gemini_lora_pipeline.py`, 0 erros Ruff/Mypy, Zero-Secret Guard ativo e CLI funcional.

---

### 🔹 IMP-0025: Autonomous Proactive Intelligence & Full E2E Lifecycle Hook Suite
- **Categoria**: `ORCHESTRATION` | `INTELLIGENCE` | `AUTOMATION` | `TRANSCENDENCE`
- **Status**: `VERIFIED` (Ref: `ADR-023`, [PR-CORP-080](docs/pull_requests/PR-CORP-080.md), [PR #104](https://github.com/jonatanciamarro/corporate-engineer/pull/104) / merge `c01bd4b`, branch `chore/IMP-0077-onnx-artifact-cleanup`; evidência 2026-12-12: 5 hooks mapeados em `.agents/hooks.json`, scripts presentes, git hooks `pre-commit`/`pre-push` instalados, 60 testes de hooks/adapters/wiring PASS, `audit --wiring --strict` PASS)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limitação Atual**: O projeto desenvolveu dezenas de componentes autônomos (prompt refiner, System 1 router, AST self-healing fixer, blast radius calculator, OTel tracer, safe storage cleaner, git link generator), mas muitos operavam sob demanda via CLI manual. Faltava integrá-los de forma 100% automática e contínua nos eventos de ciclo de vida do Antigravity (`SessionStart`, `PreInvocation`, `PreToolUse`, `PostToolUse`, `Stop`) e no Git local (`pre-commit`, `pre-push`), mantendo o orquestrador sempre 2 passos à frente.
- **Solução Proposta**:
  1. *Modelos DTO Pydantic v2 (`src/corporate_engineer/models.py`)*:
     - `AnticipationStep`, `AnticipationPlan`.
  2. *Motor de Antecipação Proativa (`src/corporate_engineer/orchestrator/anticipator.py`)*:
     - `ProactiveAnticipator`: integra `ContextAwarePromptRefiner` e `SystemOneRouter`, formula passo +1 (imediato) e passo +2 (subsequente) e gera relatórios de orientação em tempo real.
  3. *Suíte de Hooks do Ciclo de Vida (`.agents/orchestration/hooks/`)*:
     - `session_start.py` (diagnóstico de saúde, disco via `SafeStorageCleaner`, branch e living state).
     - `proactive_advisor.py` (PreInvocation: inteligência 2 passos à frente e link PR 1-clique).
     - `pre_tool_security_guard.py` (PreToolUse: Zero-Secret Guard em `write_file|edit_file`).
     - `post_tool_auto_healer.py` (PostToolUse: AST self-healing fixer, ruff format e cálculo de blast radius).
     - `session_turnover_gate.py` (Stop: portão de integridade de `state.md`).
  4. *Ativação em `.agents/hooks.json`*:
     - Mapeamento oficial dos 5 hooks com isolamento e timeouts seguros.
  5. *Git Hooks Locais (`scripts/install_git_hooks.py`)*:
     - Instalação de hooks `pre-commit` e `pre-push` garantindo pre-flight limpo antes de qualquer commit ou push.
  6. *CLI Corporativa (`src/corporate_engineer/cli.py`)*:
     - Subcomando `corporate-engineer anticipate <prompt>`.
- **Benefícios Esperados**: Sistema completamente unificado, auto-reflexivo e proativo, antecipando riscos e dependências em tempo real.
- **Componentes Afetados**: `src/corporate_engineer/models.py`, `src/corporate_engineer/orchestrator/anticipator.py`, `.agents/orchestration/hooks/`, `.agents/hooks.json`, `scripts/install_git_hooks.py`, `src/corporate_engineer/cli.py`, `tests/test_proactive_pipeline.py`.
- **Complexidade**: Média-Alta (M-L).
- **Critérios de Aceite**: Suíte de testes TDD verde, 0 erros Ruff/Mypy, todos os 5 hooks testados com sucesso, pre-flight 100% aprovado.

---

### 🔹 IMP-0026: Tri-Phase Adversarial Loop (Red Team 1.5 → Transcendência 1.6 → Verificação 1.7)
- **Categoria**: `ORCHESTRATION` | `QUALITY` | `SECURITY` | `TRANSCENDENCE`
- **Status**: `VERIFIED` (Ref: `ADR-028`, `PR-CORP-026.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limitação Atual**: O fluxo de planejamento atual (Fase 1) elabora planos e metaprompts que seguem diretamente para execução/delegação (Fase 4 e Swarm). Embora eficiente, esse design sofre com a sicoferência (*sycophancy*) dos LLMs: planos com premissas frágeis de rede, concorrência, permissões de ferramentas MCP ou edge cases patológicos são aceitos sem contestação agressiva. Quando despachados para um Swarm multi-agente, esses planos defeituosos geram desperdício de dezenas de milhares de tokens, conflitos no Fan-In e mocks ilusórios para forçar testes a passar.
- **Solução Proposta (Loop Dialético Tri-Fásico Always-On)**:
  1. *Fase 1.5 - Adversarial Red Team Attack (Passada 1)*:
     - Ataque agressivo ao plano arquitetural, DTOs e metaprompt antes de qualquer linha de código.
     - Executa modelagem de ameaças e estresse estrutural: premissas frágeis de performance, limites de concorrência/deadlocks, privilégios excessivos de ferramentas MCP, acoplamento e pontos únicos de falha (SPOF).
     - Emite `RedTeamAttackReport` com severidades (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`) e lista de vulnerabilidades conceituais.
  2. *Fase 1.6 - Architecture Transcendence & Hardening (Transcendência)*:
     - Em vez de aplicar remendos pontuais (*band-aids*), o motor sintetiza e **transcende** os pontos fracos apontados pelo Red Team.
     - Eleva o nível de abstração: substitui pontos de falha por invariantes formais, estruturas imutáveis, fallbacks determinísticos, idempotência ou desacoplamento por camadas com contenção de blast radius.
     - Emite `TranscendencePlan` com matriz de resolução formal de cada vulnerabilidade.
  3. *Fase 1.7 - Adversarial Re-Verification (Passada 2)*:
     - O Red Team executa uma segunda passada atacando diretamente a síntese transcendida.
     - Valida se as vulnerabilidades críticas foram erradicadas sem introdução de complexidade acidental.
     - Emite o veredito final (`VERIFIED` ou `HARDEN_REQUIRED` com limite de 2 voltas) e gera a **Matriz Obrigatória de Chaos Tests** (cenários de falha e caminhos negativos que o `tdd-guide` DEVE implementar antes da codificação).
  4. *Integração Always-On com Hooks e Master Orchestrator*:
     - Acionamento automático pelo `ProactiveAnticipator` e `AutonomousEngineeringGraph.run_pipeline` quando o nível de risco for `HIGH` ou `CRITICAL`, ou quando houver alocação de `SwarmCoordinator`.
     - Fast-Path bypass automático via Sistema 1 para tarefas rotineiras de baixo risco (`LOW`), garantindo zero latência desnecessária.
     - Hook de pré-execução bloqueando despacho para Swarm sem selo `VERIFIED` da Fase 1.7.
- **Benefícios Esperados**: Eliminação do retrabalho por planos furados, economia de milhares de tokens no Swarm, geração automatizada de testes de caos para o TDD e arquiteturas à prova de bala por design dialético.
- **Componentes Afetados**:
  - `src/corporate_engineer/models.py` (`RedTeamVulnerability`, `RedTeamAttackReport`, `TranscendencePlan`, `ChaosTestCase`, `RedTeamVerdict`).
  - `src/corporate_engineer/orchestrator/adversarial.py` (`AdversarialRedTeam`, `ArchitectureTranscender`, `AdversarialLoopCoordinator`).
  - `src/corporate_engineer/orchestrator/graph.py` (injeção das fases 1.5, 1.6 e 1.7 no `run_pipeline`).
  - `src/corporate_engineer/orchestrator/swarm.py` (gate adversarial pré-fan-out).
  - `src/corporate_engineer/cli.py` (subcomando `corporate-engineer plan dialectic`).
  - `tests/test_adversarial_dialectical_loop.py`.
- **Complexidade**: Média-Alta (M-L).
- **Critérios de Aceite**: Suíte de testes TDD cobrindo ataque, transcendência e verificação, 0 erros Ruff/Mypy, integração com `run_pipeline` e bloqueio de despacho de swarm para planos com falhas críticas.

---

### 🔹 IMP-0027: Conexão Total de Módulos Desconectados, Unificação de Cache AST SHA-256 e Enriquecimento E2E
- **Categoria**: `ORCHESTRATION` | `EFFICIENCY` | `ARCHITECTURE` | `QUALITY` | `TRANSCENDENCE`
- **Status**: `VERIFIED` (Ref: `ADR-025`, `PR-CORP-027.md`)
- **Data de Descoberta**: 2026-11-22 (via Swarm Max de Auditoria Técnica)
- **Problema / Limitação Atual**: O framework desenvolveu 25 melhorias de alta fidelidade, mas a auditoria concorrente com 4 agentes do Swarm Max revelou desconexões críticas: `BlastRadiusAnalyzer` re-parseava o repositório sem usar o `CachedASTCodebaseIndexer` (SHA-256); `AutonomousEngineeringGraph.run_pipeline` não consumia `ProactiveAnticipator`, `ASTSelfHealingFixer`, `SurgicalTestRunner`, `SemanticCodeEvaluator` nem `generate_pr_url` com push remoto; `QualityGateRunner` possuía scanner de segredos reduzido e desconectado de `SemanticCodeEvaluator` e `SafeStorageCleaner`; e pacotes com `__init__.py` omitiam exports públicos.
- **Solução Proposta**:
  1. *Unificação de Cache AST*: Conectar `CachedASTCodebaseIndexer` ao `BlastRadiusAnalyzer` e ao `ContextAwarePromptRefiner.find_ast_symbols()`.
  2. *Amarração no AutonomousEngineeringGraph.run_pipeline*: Acionar `ProactiveAnticipator` (PLANNING), `SurgicalTestRunner` (TDD), `ASTSelfHealingFixer` (IMPLEMENT), `SemanticCodeEvaluator` (AUDIT) e `generate_pr_url(ensure_pushed=True)` (DELIVER).
  3. *Unificação de Scanners e Gates*: Canonizar `SecretScanner` em `quality/` e enriquecer `QualityGateRunner`.
  4. *Limpeza e API Pública*: Exportar símbolos em `__init__.py` e remover código morto.
- **Benefícios Esperados**: Operação 100% sinérgica e unificada do framework, ganho substancial de desempenho em I/O e ciclo de vida autônomo completo de ponta a ponta.
- **Componentes Afetados**: `src/corporate_engineer/rag/impact.py`, `src/corporate_engineer/prompt/refiner.py`, `src/corporate_engineer/orchestrator/graph.py`, `src/corporate_engineer/quality/gate.py`, `src/corporate_engineer/models.py`, `src/corporate_engineer/__init__.py`.
- **Complexidade**: Média-Alta (M-L).
- **Critérios de Aceite**: Suíte de testes TDD verde, 0 erros Ruff/Mypy, `run_pipeline` acionando os motores unificados e pre-flight 100% aprovado.

---

### 🔹 IMP-0028: Resiliência Universal de Hooks do Ciclo de Vida e Ativação Permanente de Regras Always-On
- **Categoria**: `AUTOMATION` | `ARCHITECTURE` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-027`)
- **Data de Descoberta**: 2026-11-24
- **Problema / Limitação Atual**: Falhas de amnésia do sistema ocorriam por dois motivos: a regra principal `corp-pipeline-orchestrator.md` não continha o frontmatter `trigger: always_on`, impedindo sua injeção automática no contexto; e os comandos de hooks configurados em `.agents/hooks.json` usavam caminhos relativos ao subdiretório `.agents/`, falhando silenciosamente com `[Errno 2] No such file or directory` quando disparados a partir da raiz do repositório pelo Antigravity.
- **Solução Proposta**:
  1. *Ativação Always-On*: Inserção do frontmatter `trigger: always_on` no topo de `corp-pipeline-orchestrator.md`.
  2. *Dispatcher Universal de Hooks*: Criação de `.agents/orchestration/hooks/run_hook.py` capaz de resolver agnosticamente o workspace root, localizar o interpretador `.venv\Scripts\python.exe` e gerenciar execução in-process ou via subprocesso seguro.
  3. *Reconfiguração de Hooks*: Atualização de todos os 5 eventos em `.agents/hooks.json` (`SessionStart`, `PreInvocation`, `PreToolUse`, `PostToolUse`, `Stop`) para apontarem para o dispatcher universal.
- **Benefícios Esperados**: Eliminação completa de amnésia operacional, injeção de contexto garantida em 100% das sessões e resiliência total na execução de hooks.
- **Componentes Afetados**: `.agents/rules/corp-pipeline-orchestrator.md`, `.agents/orchestration/hooks/run_hook.py`, `.agents/hooks.json`, `tests/test_hook_resilience_and_rule_triggers.py`.
- **Complexidade**: Baixa-Média (S-M).
- **Critérios de Aceite**: 100% dos testes em `test_hook_resilience_and_rule_triggers.py` passando, 0 erros Ruff/Mypy, hooks executando sem erro.

---

### 🔹 IMP-0029: Continuous Capability Auto-Wiring & Invariante de Potência Máxima (Zero Código Órfão)
- **Categoria**: `QUALITY` | `ARCHITECTURE` | `ORCHESTRATION` | `TRANSCENDENCE`
- **Status**: `VERIFIED` (Ref: `ADR-029`, `PR-CORP-029.md`)
- **Data de Descoberta**: 2026-11-24
- **Problema / Limitação Atual**: Módulos e recursos recém-criados corriam o risco de permanecer desconectados (sem re-exportação em `__init__.py`, sem flags na CLI, sem testes associados ou sem integração ao pipeline autônomo), gerando "dívida de desconexão" e operando abaixo do potencial máximo.
- **Solução Proposta**:
  1. *Invariante 9*: Estabelecer no `AGENTS.md` e `GEMINI.md` a regra mandatória de que toda nova implementação deve estar conectada nos 5 elos (contratos DTO, exportação pública, CLI, prompt refiner e pipeline autônomo).
  2. *Auditor Estático de Auto-Conexão*: Implementar `CapabilityWiringAuditor` em `src/corporate_engineer/quality/wiring_auditor.py` para verificar AST, imports, exports públicos, cobertura de testes e orfandade de código.
  3. *CLI Flag e Pipeline Integration*: Adicionar flag `--wiring` ao comando `audit` e acoplar a verificação ao `QualityGateRunner` e à fase de `AUDIT` do `AutonomousEngineeringGraph.run_pipeline`.
  4. *Auto-Conexão Ativa*: Conectar e exportar todos os 9 módulos que estavam desconectados em `orchestrator`, `quality`, `system_one` e no módulo raiz.
- **Benefícios Esperados**: Garantia automatizada de 100% de potência em todas as capacidades do framework, zero módulos órfãos e feedback preventivo imediato no pre-flight.
- **Componentes Afetados**: `src/corporate_engineer/models.py`, `src/corporate_engineer/quality/wiring_auditor.py`, `src/corporate_engineer/quality/gate.py`, `src/corporate_engineer/cli/commands/quality.py`, `src/corporate_engineer/orchestrator/graph.py`, `AGENTS.md`, `GEMINI.md`, `.agents/rules/corporate-quality-gate.md`, `tests/test_auto_wiring_integrity.py`.
- **Complexidade**: Média-Alta (M-L).
- **Critérios de Aceite**: 100% dos testes em `test_auto_wiring_integrity.py` passando, comando `audit --wiring` validando 0 módulos desconectados, pre-flight 100% aprovado.

---

### 🔹 IMP-0030: Resiliência de Concorrência, Sincronização & Eliminação de Erros Silenciosos (Pacote 1)
- **Categoria**: `RELIABILITY` | `ARCHITECTURE` | `ORCHESTRATION`
- **Status**: `VERIFIED` (Ref: `ADR-030`, `PR-CORP-030.md`)
- **Data de Descoberta**: 2026-11-24
- **Problema / Limitação Atual**: A auditoria sênior identificou vulnerabilidades críticas em protocolos e concorrência:
  1. `git_utils.py:158-171`: `is_branch_pushed()` retorna `True` quando `git rev-parse` falha com erro não-zero, falsificando sincronização com origin.
  2. `mcp/client.py:255-273`: `call_tool()` no cliente SSE extrai `res.get("result", {}).get("isError")`, mas erros JSON-RPC 2.0 vêm na chave raiz `error`, fazendo com que erros do servidor MCP sejam reportados como sucesso (`is_error=False`).
  3. `orchestrator/swarm.py:95-133, 189-196`: `dispatch_task()` inicializa `success = True` e nunca atualiza para `False` quando a chamada falha, fazendo `run_fan_out()` aprovar deliberações mesmo com falhas de ferramentas.
  4. `telemetry/tracer.py:44-56`: `AgentTracer` usa `threading.local` para `_active_stack`, causando vazamento de contexto e corrupção de hierarquia entre coroutines assíncronas concorrentes na mesma thread.
  5. `mcp/hub.py:22-147`: Falta de travas de concorrência (`_lock`) causando race conditions e `RuntimeError` durante iteração/modificação simultânea de servidores e ferramentas por múltiplos agentes.
  6. `orchestrator/swarm.py:44`: Uso de `threading.Lock` não-reentrante ao invés de `threading.RLock`.
- **Solução Proposta**:
  1. Validar `proc_head.returncode != 0` em `is_branch_pushed()` retornando `False` com warning explicativo.
  2. Inspecionar envelope de erro `if "error" in res:` no cliente MCP, marcando `is_error=True`.
  3. Setar `success = False` em `dispatch_task()` do Swarm quando a ferramenta falhar e checar `r.success and not r.error` em `run_fan_out()`.
  4. Migrar `_active_stack` no `AgentTracer` de `threading.local` para `contextvars.ContextVar`.
  5. Implementar `self._lock = threading.RLock()` em `MCPEnterpriseHub` e migrar `SwarmCoordinator` para `RLock`.
- **Benefícios Esperados**: Concorrência 100% thread-safe e async-safe, eliminação de falsos sucessos operacionais e garantia estrita do protocolo de push remoto.
- **Componentes Afetados**: `src/corporate_engineer/git_utils.py`, `src/corporate_engineer/mcp/client.py`, `src/corporate_engineer/mcp/hub.py`, `src/corporate_engineer/orchestrator/swarm.py`, `src/corporate_engineer/telemetry/tracer.py`.
- **Complexidade**: Média-Alta (M-L).
- **Critérios de Aceite**: Suíte TDD cobrindo todos os cenários com 100% PASS, 0 erros de linter e tipagem estrita.

---

### 🔹 IMP-0031: Blindagem de Qualidade, Segurança & Sandboxing de Mutação (Pacote 2)
- **Categoria**: `QUALITY` | `SECURITY`
- **Status**: `VERIFIED` (Ref: `ADR-031`, `PR-CORP-031.md`)
- **Data de Descoberta**: 2026-11-24
- **Problema / Limitação Atual**: O sandbox temporário de mutação omitia `src/` do PYTHONPATH, testando código não-mutado; o scanner de segredos possuía bypass para chaves modernas da OpenAI (`sk-proj-`, `sk-svcacct-`, `sk-live-` com `_` / `-`) e Anthropic (`sk-ant-api03-...`); o Storage Cleaner aceitava raízes de disco (`C:\`, `/`), `Path.home()`, diretórios de sistema, symlinks e prefixos OneDrive corporativos como seguros para deleção; a re-verificação da Fase 1.7 Adversarial retornava sempre `is_blocked=False` sem validação real.
- **Solução Proposta**: Injetar `src/` prioritariamente no PYTHONPATH do sandbox de mutação com guarda PEP 420 e fallback de cópia; sincronizar regexes modernas de OpenAI/Anthropic/AWS nas 3 cópias autorizadas (`secret_scanner.py`, `tool_security_guard.py` e `.agents/skills/corp-pipeline/scripts/secret_scanner.py`); blindar `is_path_safe()` em 13 camadas no Storage Cleaner; implementar re-verificação genuína em 5 etapas na Fase 1.7 do `AdversarialRedTeam`, refinamento em loop de 2 rodadas e `arch_summary` real em `ArchitectureTranscender`.
- **Benefícios Esperados**: Blindagem contra acidentes catastróficos no SO, eficácia real dos testes de mutação contra código mutado, erradicação de falsos negativos em vazamentos de credenciais modernas e ciclo dialético adversarial efetivo.
- **Componentes Afetados**: `src/corporate_engineer/quality/mutation.py`, `src/corporate_engineer/quality/secret_scanner.py`, `src/corporate_engineer/quality/tool_security_guard.py`, `.agents/skills/corp-pipeline/scripts/secret_scanner.py`, `src/corporate_engineer/quality/storage_cleaner.py`, `src/corporate_engineer/orchestrator/adversarial.py`, `tests/test_imp0031_mutation_sandbox.py`, `tests/test_imp0031_security_and_storage.py`, `tests/test_imp0031_adversarial_reverification.py`.
- **Complexidade**: Média-Alta (M-L).
- **Critérios de Aceite**: 52 novos casos de teste IMP-0031 PASS (361/361 testes globais PASS), 0 erros Ruff/Mypy, Secret Scan PASS e 48/48 módulos auto-wired.

---

### 🔹 IMP-0032: Integridade da CLI, Output Contratos & Dynamic Hook Dispatching (Pacote 3)
- **Categoria**: `ARCHITECTURE` | `AUTOMATION`
- **Status**: `VERIFIED` (Ref: `ADR-033`, `PR-CORP-036.md`)
- **Data de Descoberta**: 2026-11-24
- **Problema / Limitação Atual**: O `run_hook.py` possui whitelist estática rejeitando hooks dinâmicos em `.venv`; comandos CLI vazam texto informativo no `stdout` quando `--format json` é solicitado com `--output`; o comando `eval` aprova diretórios inexistentes com nota 100%; o comando `mcp` sem ação retorna 0 silenciosamente.
- **Solução Proposta**: Implementar descoberta dinâmica de hooks via `runpy.run_path`; redirecionar logs informativos para `sys.stderr` em saídas JSON; validar existência de alvos em `eval`; tornar subcomando `mcp` obrigatório.
- **Benefícios Esperados**: Conformidade estrita com padrões POSIX CLI, usabilidade e suporte universal a qualquer hook de ciclo de vida.
- **Componentes Afetados**: `.agents/orchestration/hooks/run_hook.py`, `src/corporate_engineer/cli/commands/rag.py`, `src/corporate_engineer/cli/commands/mcp.py`, `src/corporate_engineer/cli/commands/prompt.py`.
- **Complexidade**: Média (M).
- **Critérios de Aceite**: Testes CLI cobrindo saídas JSON válidas, exit codes corretos e disparo dinâmico de hooks.

---

### 🔹 IMP-0033: AI Systems, RAG Cache Starvation & Unificação de Dívidas Técnicas (Pacote 4)
- **Categoria**: `EFFICIENCY` | `MAINTAINABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-033`, `PR-CORP-036.md`)
- **Data de Descoberta**: 2026-11-24
- **Problema / Limitação Atual**: Em `CachedASTCodebaseIndexer.get_all_symbol_names()`, se um arquivo está em cache, o rastreamento da base inteira é pulado; a acurácia no Benchmark divide por `successful_runs` ao invés de `total_runs`; o validador LoRA de Remotion confunde generics TS com JSX unclosed tags; `prompt/refiner.py` mantém referência ao monólito deletado `cli.py`.
- **Solução Proposta**: Corrigir starvation de cache AST; corrigir fórmula de acurácia estatística no Benchmark; aprimorar regex de tags JSX em Remotion; limpar referências a arquivos mortos e unificar helpers de formatação CLI.
- **Benefícios Esperados**: Precisão do índice AST, métricas confiáveis de benchmark e eliminação de dívidas técnicas acumuladas.
- **Componentes Afetados**: `src/corporate_engineer/rag/cached_ast_indexer.py`, `src/corporate_engineer/system_one/benchmark.py`, `src/corporate_engineer/lora/validator.py`, `src/corporate_engineer/prompt/refiner.py`.
- **Complexidade**: Média-Alta (M-L).
- **Critérios de Aceite**: Testes de RAG e benchmark aprovados, zero referências obsoletas.

---

### 🔹 IMP-0034: Sincronização de Regexes Modernos de Segredos no `LoraVertexExporter`
- **Categoria**: `SECURITY`
- **Status**: `VERIFIED` (Ref: `ADR-032`, `PR-CORP-035.md`)
- **Data de Descoberta**: 2026-11-25
- **Problema / Limitação Atual**: `src/corporate_engineer/lora/exporter.py` (linha 17) utiliza o padrão legado `re.compile(r"sk-[0-9A-Za-z]{20,}")` em `SECRET_PATTERNS`, o que não captura chaves modernas com hífen ou underscore (`sk-proj-...`, `sk-svcacct-...`, `sk-live-...`, `sk-ant-api03-...`) durante a redação automática de arquivos `.jsonl` exportados para fine-tuning LoRA.
- **Solução Proposta**: Sincronizar `LoraVertexExporter` com os padrões canônicos de OpenAI e Anthropic definidos em `CanonicalSecretScanner` (`src/corporate_engineer/quality/secret_scanner.py`) e adicionar teste de regressão dedicado em `tests/test_gemini_lora_pipeline.py`.
- **Benefícios Esperados**: Eliminação de risco de vazamento de credenciais modernas em datasets `.jsonl` exportados para fine-tuning.
- **Componentes Afetados**: `src/corporate_engineer/lora/exporter.py`, `tests/test_gemini_lora_pipeline.py`.
- **Complexidade**: Baixa (S).
- **Riscos**: Mínimos; manter proteção contra falsos positivos em tokens textuais curtos iniciados por `sk-`.
- **Critérios de Aceite**: Testes unitários de regressão comprovando redação de chaves `sk-proj-`, `sk-svcacct-`, `sk-live-` e `sk-ant-api03-` no exportador LoRA, além de Pre-Flight 100% aprovado.

---

### 🔹 IMP-0035: Hardening `shell=False` no `LocalMCPToolAdapter`, Higiene Git & `README.md` (Pacote P0)
- **Categoria**: `SECURITY` | `MAINTAINABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-032`, `PR-CORP-035.md`)
- **Data de Descoberta**: 2026-11-26
- **Problema / Limitação Atual**: `LocalMCPToolAdapter._handle_shell()` (`src/corporate_engineer/mcp/client.py`) valida apenas `tokens[0]` e executa com `shell=True`, permitindo bypass via encadeamento (`&&`, `||`, `;`, `|`), redirecionamento ou execução inline (`python -c`). Além disso, `src/corporate_engineer.egg-info/` está rastreado no Git, registros `.agents/orchestration/` contêm paths `file:///e:/...`, scripts pessoais de tuning Windows estão misturados ao framework e o `README.md` não documenta o pacote Python nem a CLI.
- **Solução Proposta**: Refatorar `_handle_shell()` para `shlex.split` + `shell=False` com bloqueio de metacaracteres de shell e flags inline (`-c`, `-e`, `--eval`), remover `.egg-info` do Git, substituir links locais por caminhos relativos, remover os scripts/docs pessoais de Windows e reescrever o `README.md` com arquitetura, instalação, CLI e status honesto.
- **Benefícios Esperados**: Eliminação de vetor crítico de command injection, repositório limpo e apresentação profissional para avaliação técnica.
- **Componentes Afetados**: `src/corporate_engineer/mcp/client.py`, `tests/test_mcp_client.py`, `README.md`, `.agents/orchestration/*-registry.md`, `src/corporate_engineer.egg-info/`, remoção de `scripts/*windows*`, `scripts/*interview*`, `docs/architecture/windows_optimization_architecture.md`, `tests/test_windows_optimization_scripts.py`.
- **Complexidade**: Média (M).
- **Critérios de Aceite**: Testes TDD comprovando bloqueio de `&&`, `;`, `|`, `python -c` e funcionamento normal de `python --version` com `shell=False`; zero links `file:///e:/` nos registros; `egg-info` fora do índice Git; Pre-Flight 100% verde.

---

### 🔹 IMP-0036: Integridade e Inferência Real nos Motores `System-One` (`ONNX`, `Outlines`, `Trainer`)
- **Categoria**: `ARCHITECTURE` | `EFFICIENCY`
- **Status**: `VERIFIED` (Ref: `ADR-033`, `PR-CORP-036.md`)
- **Data de Descoberta**: 2026-11-26
- **Problema / Limitação Atual**: `ONNXNLIDecisionEngine` delega 100% ao `HeuristicDecisionEngine` mesmo quando `has_model()` é `True` (rotulando `engine_name="onnx-nli"`); `OutlinesDecisionEngine` reinstancia `Qwen/Qwen2.5-0.5B-Instruct` dentro de `decide_choice()` a cada chamada; `SystemOneTrainer.generate_colab_recipe()` apenas imprime mensagem de exportação ONNX sem converter o modelo.
- **Solução Proposta**: Implementar carregamento lazy + inferência real via `onnxruntime` (ou explicitar `engine_name="heuristic-fallback"` sempre que heurística rodar), cachear o modelo no `OutlinesDecisionEngine` e implementar exportação ONNX real (`optimum` / `torch.onnx`) na receita Colab.
- **Benefícios Esperados**: Eliminação de métricas/labels enganosos e execução real de SLM local quando habilitado.
- **Componentes Afetados**: `src/corporate_engineer/system_one/nli_engine.py`, `src/corporate_engineer/system_one/outlines_engine.py`, `src/corporate_engineer/system_one/trainer.py`, `tests/test_system_one*.py`.
- **Complexidade**: Alta (L).

---

### 🔹 IMP-0037: Suporte Real a `text/event-stream` (SSE) no `RemoteMCPSSEClient`
- **Categoria**: `INTEGRATION` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-034`, `PR-CORP-037.md`)
- **Data de Descoberta**: 2026-11-26
- **Problema / Limitação Atual**: `RemoteMCPSSEClient._send_request()` envia `POST` síncrono esperando JSON puro (`json.loads`), falhando caso o servidor responda `Content-Type: text/event-stream` com frames `event:` / `data:`.
- **Solução Proposta**: Implementar parser de frames SSE (`text/event-stream`) sobre o stream HTTP mantendo compatibilidade com respostas `application/json`.
- **Componentes Afetados**: `src/corporate_engineer/mcp/client.py`, `tests/test_mcp_client.py`.
- **Complexidade**: Média (M).

---

### 🔹 IMP-0038: Executores Plugáveis Reais no `SwarmCoordinator` & `AutonomousEngineeringGraph`
- **Categoria**: `ORCHESTRATION` | `ARCHITECTURE`
- **Status**: `VERIFIED` (Ref: `ADR-034`, `PR-CORP-037.md`)
- **Data de Descoberta**: 2026-11-26
- **Problema / Limitação Atual**: `SwarmCoordinator.dispatch_task()` retorna strings fixas de `ROLE_SPECIALIZATIONS` e invoca ferramentas MCP com `{}`; `AutonomousEngineeringGraph.run_pipeline()` grava stub em memória na fase `IMPLEMENT` sem executar um agente/executor real.
- **Solução Proposta**: Introduzir protocolo `AgentExecutor` / `RoleAnalyzer` plugável (com analisadores locais baseados em AST/Ruff/Mypy/SecretScanner por padrão e hook opcional para LLM), sinalizando explicitamente modo determinístico vs LLM nos relatórios.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/swarm.py`, `src/corporate_engineer/orchestrator/graph.py`, `src/corporate_engineer/models.py`.
- **Complexidade**: Alta (L).

---

### 🔹 IMP-0039: Auditoria por Imports AST Reais no `CapabilityWiringAuditor`
- **Categoria**: `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-034`, `PR-CORP-037.md`)
- **Data de Descoberta**: 2026-11-26
- **Problema / Limitação Atual**: `CapabilityWiringAuditor.audit()` verifica cobertura de testes por busca de substring (`mod_stem in t_content`), sujeita a falsos positivos quando um nome aparece em comentário ou string.
- **Solução Proposta**: Inspecionar nós `ast.Import` e `ast.ImportFrom` nos arquivos `tests/test_*.py` para validar vinculação semântica real.
- **Componentes Afetados**: `src/corporate_engineer/quality/wiring_auditor.py`, `tests/test_auto_wiring_integrity.py`.
- **Complexidade**: Baixa-Média (S-M).

---

### 🔹 IMP-0040: Imutabilidade Estrita (`ConfigDict(frozen=True)`) nos Modelos Pydantic v2
- **Categoria**: `MAINTAINABILITY` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-035`)
- **Data de Descoberta**: 2026-11-26
- **Problema / Limitação Atual**: Os DTOs em `src/corporate_engineer/models.py` são mutáveis por padrão, permitindo mutação in-place em relatórios e estados, contrariando a regra de imutabilidade do projeto.
- **Solução Proposta**: Adotar `model_config = ConfigDict(frozen=True)` nos DTOs de contrato/relatório e atualizar pontos de construção para usar `model_copy(update=...)`.
- **Componentes Afetados**: `src/corporate_engineer/models.py`, consumidores em `src/corporate_engineer/` e `tests/`.
- **Complexidade**: Média (M).

---

### 🔹 IMP-0041: Curadoria e Enxugamento de `.agents/skills/` (DAILY vs LIBRARY)
- **Categoria**: `MAINTAINABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-035`)
- **Data de Descoberta**: 2026-11-26
- **Problema / Limitação Atual**: O diretório `.agents/skills/` contém 331 pastas (em sua maioria skills genéricas de outras stacks como Perl, Yoruba, Cisco IOS, Laravel, Swift), gerando ruído visual e impressão de bloat gerado por IA na avaliação do repositório.
- **Solução Proposta**: Manter apenas as skills core usadas pelo `corporate-engineer` (Python, TDD, Security, MCP, Corp-Pipeline, Architecture) e mover ou referenciar o catálogo externo via documentação/índice sob demanda.
- **Componentes Afetados**: `.agents/skills/`, `.agents/skills-library/`, `.agents/orchestration/skills-registry.md`, `.agents/ecc-install-state.json`.
- **Complexidade**: Baixa-Média (S-M).















---

### IMP-0042: Runtime Alignment, MCP Server Nativo & Honestidade CLI
- **Categoria**: ORCHESTRATION / ARCHITECTURE / CAPABILITY
- **Status**: `VERIFIED` (Ref: ADR-036, PR-CORP-042.md)
- **Data**: 2026-11-27
- **Problema**: Framework reportava execucoes bem-sucedidas sem code_executor real; hooks excessivos; hooks.json usava py (inexistente como python no PATH Windows WDAG); workflows com refs legadas Claude Code; sem MCP nativo; state.md ~90 KB.
- **Solucao**: CorporateEngineerMCPServer stdio 6 tools; honestidade de execucao (SIMULATED_NO_EXECUTOR, SKIPPED, fallback_reason); hooks enxutos (<=600 chars, short-circuit {}); limpeza completa de .agents/; state.md <12 KB.
- **Componentes**: mcp/server.py, orchestrator/{hooks_runner,graph,swarm,adversarial}.py, system_one/, quality/{surgical_runner,wiring_auditor}.py, git_utils.py, models.py, .agents/plugins/corporate-engineer/, .agents/hooks.json, .agents/orchestration/hooks/, .agents/workflows/, docs/history/state_archive_v1.md
- **Pre-Flight**: 436/436 PASS (239.31s), 0 erros Ruff (188 arquivos), 0 erros Mypy (108 arquivos), 0 secrets, audit --wiring 49/49, MCP RC=0/6 tools, state.md <12 KB, 0 refs legadas.
- **Swarm**: tdd-author, mcp-engineer, cli-engineer, agents-cleaner, verifier -- Verifier Pre-Flight APPROVED.

---

### 🔹 IMP-0043: Red Team + Transcendência Automáticos no `PreInvocation`, Planejamento `MEDIUM`/`HIGH` & Tool MCP `dialectic`
- **Categoria**: `ORCHESTRATION` | `ARCHITECTURE` | `CAPABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-037`, `PR #42` / `PR-CORP-044.md`)
- **Data**: `2026-11-29`
- **Problema**: No fluxo interativo do chat, `PreInvocation` acionava apenas `PromptRefiner` e `SystemOneRouter`, deixando `AdversarialRedTeam` + `ArchitectureTranscender` restritos à CLI (`run`/`dialectic`), e o servidor MCP não expunha `dialectic`.
- **Solução**: Acoplamento do `AdversarialLoopCoordinator` em `ProactiveAnticipator.anticipate()` e `hooks_runner.generate_pre_invocation_hook_output()` para risco `MEDIUM`/`HIGH` (respeitando teto `<= 300` chars no turno 1 e fast-path em `LOW`), adição da tool read-only `dialectic` em `CorporateEngineerMCPServer` e acoplamento obrigatório nas regras/workflows de planejamento.
- **Componentes**: `models.py`, `orchestrator/anticipator.py`, `orchestrator/hooks_runner.py`, `mcp/server.py`, `.agents/rules/corp-pipeline-orchestrator.md`, `.agents/workflows/plan.md`, `.agents/skills/plan_v2/SKILL.md`, `docs/adr/ADR-037-preinvocation-redteam-transcendence-and-mcp-dialectic.md`, `tests/test_preinvocation_redteam_and_mcp_dialectic.py`.

---

### 🔹 IMP-0044: Fallback de Resolução `python` (`py` / `sys.executable`) & Injeção de `.venv` no `PATH` em `launch_mcp.py`
- **Categoria**: `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `PR-CORP-045.md` / `PR #43`)
- **Data**: `2026-11-29`
- **Problema**: Em sessões sem `python` no `PATH` global (ex.: Windows Sandbox `WDAGUtilityAccount` executando `.venv\Scripts\pytest` diretamente conforme `AGENTS.md`), `test_workspace_plugin_logo_and_plugin_root_cwd_resolution` falhava em `shutil.which("python")` e `launch_mcp.py` não propagava o diretório do `.venv` para o `PATH` dos subprocessos MCP.
- **Solução**: Adicionado helper `_resolve_mcp_command()` em `tests/test_mcp_server_and_plugin.py` (com fallback para `py` no Windows e `sys.executable`) e `build_child_env()` em `.agents/plugins/corporate-engineer/launch_mcp.py` para prepender `target_python.parent` ao `PATH` do processo filho, além de 2 testes Shift-Left TDD dedicados.
- **Componentes**: `.agents/plugins/corporate-engineer/launch_mcp.py`, `tests/test_mcp_server_and_plugin.py`.

---

### 🔹 IMP-0045: Staff Tech Lead & Mentor Engine Automático (ADR-038)
- **Categoria**: `CAPABILITY` | `TRANSCENDENCE`
- **Status**: `VERIFIED` (Ref: `ADR-038`, `PR #44` / `PR-CORP-046.md`, mergeado em `origin/main` `078c369`)
- **Data**: `2026-11-29`
- **Problema**: O pipeline entregava código, ADRs e relatórios técnicos sem traduzir as decisões em analogia didática, macetes práticos de produção e defesa estruturada de entrevista nível Senior/Staff.
- **Solução**: `StaffMentorEngine` ancorado em AST/`BlastRadiusAnalyzer`/`AdversarialLoopCoordinator`, DTOs `_FrozenDTO`, disparo adaptativo por risco no `ProactiveAnticipator`/`PreInvocation` (`MENTOR:TIP` vs `MENTOR:FULL`), subcomando CLI `staff-brief`, tool MCP read-only `staff_brief`, skill `DAILY` `staff-mentor` e persona `staff-tech-lead-mentor.md`.
- **Componentes**: `models.py`, `orchestrator/staff_mentor.py`, `orchestrator/anticipator.py`, `orchestrator/hooks_runner.py`, `prompt/refiner.py`, `cli/{commands/orchestrator,parser,main}.py`, `mcp/server.py`, `.agents/{agents/staff-tech-lead-mentor.md,skills/staff-mentor/,rules/corp-pipeline-orchestrator.md,skills/corp-pipeline/,skills/plan_v2/}`, `docs/adr/ADR-038-staff-tech-lead-mentor-and-interview-engine.md`, `tests/test_staff_mentor_engine.py`.
- **Pre-Flight**: `455/455 PASS` em `origin/main` (`078c369`), Ruff `0` erros, Mypy `0` erros, Secret Scan `0`, `audit --wiring` PASS (`50/50`).

---

### 🔹 IMP-0046: Unificação das Fases Completas no Pipeline Principal & FSM (ADR-039)
- **Categoria**: `ORCHESTRATION` | `ARCHITECTURE`
- **Status**: `VERIFIED` (Ref: `ADR-039`, `PR #45` / `PR-CORP-047.md`, mergeado em `origin/main` `63868d6`)
- **Data**: `2026-11-29`
- **Problema**: `corp-pipeline-orchestrator.md`, `corp-pipeline/SKILL.md` e a máquina de estados `AutonomousEngineeringGraph` / `DAG_PHASES` não expunham as fases completas (`0`, `1`, `1.5 Red Team`, `1.6 Transcendência`, `1.7 Re-Verificação / Chaos Matrix`, `Gate 1`, `2 TDD`, `3 Implement`, `4 Audit`, `5 Deliver / Gate 2`, `6 State`) no pipeline principal.
- **Solução**: Adicionados `step_red_team()`, `step_transcend()`, `step_reverify()` e campos frozen (`adversarial_verdict`, `chaos_matrix`, `structural_invariants`, `phase_history`) em `AgentState`/`graph.py`, atualizados `DAG_PHASES`, `DAG_TRANSITIONS`, `fsm_to_mermaid()`, `PromptRefiner` e unificados os fluxos de `corp-pipeline-orchestrator.md`, `corp-pipeline/SKILL.md` e `workflow-registry.md`.
- **Componentes**: `models.py`, `orchestrator/graph.py`, `cli/commands/orchestrator.py`, `prompt/refiner.py`, `.agents/{rules/corp-pipeline-orchestrator.md,skills/corp-pipeline/SKILL.md,orchestration/workflow-registry.md}`, `docs/adr/ADR-039-complete-pipeline-phases-and-fsm-dialectic.md`, `tests/test_complete_pipeline_phases.py`.
- **Pre-Flight**: `463/463 PASS` pós-merge na `main`, Ruff `0` erros, Mypy `0` erros, Secret Scan `0`, `audit --wiring` PASS (`50/50`).

---

### 🔹 IMP-0047: ONNX Runtime Padrão no Sistema 1, Launcher Cross-Platform MCP & Zero Fallbacks Silenciosos (ADR-040)
- **Categoria**: `RELIABILITY` | `ARCHITECTURE` | `OBSERVABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-040`, `PR #46` / `PR-CORP-048.md`, mergeado em `origin/main` `421b563`)
- **Data**: `2026-12-01`
- **Problema**: `SystemOneRouter()` e `decide --engine auto` instanciavam `HeuristicDecisionEngine()` por padrão; fallbacks de ONNX/Outlines/hooks eram silenciosos sem log estruturado em `stderr`; `mcp_config.json` e `.agents/hooks.json` dependiam de `python`/`py` no `PATH` global antes da `.venv`.
- **Solução**: Camada central `src/corporate_engineer/telemetry/fallback.py` (`FallbackEvent`, `emit_fallback_event`, `capture_fallback_events` via `stderr` JSON sem poluir `stdout`), `ONNXNLIDecisionEngine` padrão em `SystemOneRouter` e `decide --engine auto` com auto-descoberta de `models/*.onnx` e propagação de `engine_name`/`fallback_reason`/`fallback_warnings`, wrapper Node `launch_mcp.mjs` em `mcp_config.json`, prioridade `.venv` em `.agents/hooks.json` e logs JSON de fallback em `launch_mcp.py`, `run_hook.py` e `proactive_advisor.py`.
- **Componentes**: `pyproject.toml`, `models.py`, `telemetry/{__init__.py,fallback.py}`, `__init__.py`, `prompt/refiner.py`, `system_one/{nli_engine.py,outlines_engine.py,router.py}`, `orchestrator/{anticipator.py,hooks_runner.py}`, `cli/commands/{system_one.py,orchestrator.py}`, `.agents/{hooks.json,orchestration/hooks/{run_hook.py,proactive_advisor.py},plugins/corporate-engineer/{launch_mcp.mjs,launch_mcp.py,mcp_config.json}}`, `docs/adr/ADR-040-onnx-default-mcp-wrapper-and-observable-fallbacks.md`, `tests/test_fallback_telemetry_and_onnx_default.py`.
- **Pre-Flight**: Pós-merge `origin/main` (`63868d6`), Ruff `0` erros, Mypy `0` erros, Secret Scan `0`, `audit --wiring` PASS (`51/51`).

---

### 🔹 IMP-0048: `EnvironmentDoctor`, Auto-Remediação em Escopo Seguro & Política `Resolution-First` (ADR-041)
- **Categoria**: `RELIABILITY` | `AUTOMATION` | `TRANSCENDENCE`
- **Status**: `VERIFIED` (Ref: `ADR-041`, `PR-CORP-049.md` / `PR #47` `71eed4c`)
- **Data**: `2026-12-01`
- **Problema**: Dependências de runtime (como `msvcp140.dll`/`vcruntime140*.dll` para `onnxruntime` no Windows Sandbox) geravam apenas avisos passivos via `FallbackEvent`, sem auto-reparo fechado em escopo `SAFE_LOCAL`, e modelos CausalLM (`models/model.onnx`) não possuíam guarda contra pontuação indevida de vocabulário.
- **Solução**: `EnvironmentDoctor` (`quality/doctor.py`) com loop `Probe -> Remediate (SAFE_LOCAL) -> Re-Verify -> Circuit Breaker`, `register_windows_dll_directories()` + `msvc-runtime` no extra `[onnx]` (`onnxruntime 1.32.0` carregando nativamente na `.venv`), guarda `CausalLM` em `nli_engine.py`, CLI `doctor [--fix]`, tool MCP read-only `env_doctor`, `ProactiveAnticipator.doctor_summary` e diretriz `Resolution-First` em `corp-pipeline-orchestrator.md`.
- **Componentes**: `pyproject.toml`, `models.py`, `telemetry/fallback.py`, `quality/{doctor.py,__init__.py}`, `__init__.py`, `system_one/nli_engine.py`, `orchestrator/{anticipator.py,hooks_runner.py}`, `prompt/refiner.py`, `cli/{commands/quality.py,parser.py,main.py}`, `mcp/server.py`, `.agents/rules/corp-pipeline-orchestrator.md`, `docs/adr/ADR-041-environment-doctor-and-resolution-first-auto-remediation.md`, `tests/test_doctor.py`.
- **Pre-Flight**: `477/477 PASS` (`95.60s`), Ruff `0` erros (`208` arquivos), Mypy `0` erros (`116` arquivos), Secret Scan `0`, `audit --wiring` PASS (`52/52`).

---

### 🔹 IMP-0049: Sistema 1 Dual (`Cross-Encoder NLI` + `CausalLM` Target-Token Scoring) & Extrator de Dataset Real Anti-Leakage (ADR-042)
- **Categoria**: `EFFICIENCY` | `ARCHITECTURE` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-042`, `PR #48` `a168335` + follow-up `PR-CORP-051.md` na branch `perf/IMP-0049-nli-alignment-and-batching`)
- **Data**: `2026-12-01`
- **Problema**: `SystemOneTrainer` gerava apenas receita `CausalLM` (`Qwen2.5-0.5B-Instruct`, `vocab_size=151936`) bloqueada pela guarda NLI em `ONNXNLIDecisionEngine` (`len(logits) > 1000`), e `SystemOneDatasetGenerator` dependia de ~46 templates sintéticos sem extração real do repositório nem split anti-leakage.
- **Solução**: Arquitetura Dual em `SystemOneTrainer` (`training_mode="nli"` padrão via `AutoModelForSequenceClassification` + `ORTModelForSequenceClassification` Int8 e modo `"causal_lm"` opcional), leitura de `id2label` de `config.json` e scoring calibrado de tokens-alvo (`allow_causal_lm_scoring=False` por padrão) em `ONNXNLIDecisionEngine`, e novo `RepoDatasetExtractor` colhendo `git log`, ADRs e backlog com sanitização `CanonicalSecretScanner`, deduplicação SHA-256, split agrupado por `source_group` e síntese de pares NLI.
- **Componentes**: `models.py`, `system_one/{repo_extractor,nli_engine,trainer,__init__}.py`, `__init__.py`, `cli/commands/system_one.py`, `prompt/refiner.py`, `docs/adr/ADR-042-system-one-dual-onnx-nli-and-real-repo-dataset.md`, `tests/test_system_one_dual_and_repo_extractor.py`.

---

### 🔹 IMP-0050: Sistema 1 Onda 2 — Triagem Semântica de Falhas, Poda AST/MCP, Juiz Red Team NLI & Guarda `PreToolUse`
- **Categoria**: `QUALITY` | `SECURITY` | `EFFICIENCY`
- **Status**: `VERIFIED` (Ref: `ADR-043`, `PR-CORP-052`, branch `feat/IMP-0050-system-one-wave2-semantic-triage-and-guards`; Pre-Flight `495/495 PASS`, `53/53` wired)
- **Data**: `2026-12-01`
- **Problema**: `triage_failure`, `prune_context` (`system_one/router.py`), `prune_tools_for_prompt` (`mcp/hub.py`), estimativa de risco em `ProactiveAnticipator`/`ContextAwarePromptRefiner`, filtro de negações em `AdversarialLoopCoordinator` e guarda comportamental de shell em `tool_security_guard.py` ainda dependem de heurísticas léxicas/regex.
- **Solução Proposta**: Expandir o dataset real com tracebacks (`pytest`/`mypy`/`ruff`), pares ferramenta/símbolo AST, eixos Red Team com negações e comandos shell seguros vs. destrutivos, migrando essas 4 frentes para inferência calibrada via Sistema 1 ONNX.
- **Componentes Afetados**: `system_one/{router,dataset}.py`, `mcp/hub.py`, `orchestrator/{anticipator,adversarial}.py`, `prompt/refiner.py`, `quality/tool_security_guard.py`.
- **Complexidade**: Média-Alta (M-L).

---

### 🔹 IMP-0051: Sistema 1 Onda 3 — Roteamento de Skills (`DAILY`/`LIBRARY`), Filtro de Mutantes Equivalentes & Active Learning
- **Categoria**: `TRANSCENDENCE` | `EFFICIENCY` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-045`, `PR #52` — merge `bbd5287`, branch `feat/IMP-0051-s1-wave3-skill-routing-and-active-learning`; 4 frentes + tools `skill_route`/`active_learning_report` + modos CLI)
- **Data**: `2026-12-01`
- **Problema**: Seleção de skills em `.agents/skills/` vs `.agents/skills-library/`, ranqueamento de pontos de mutação úteis em `MutationTestingEngine`, pontuação semântica da Banca Simulada (`StaffMentorEngine`) e coleta de amostras com baixa confiança (`confidence < 0.65`) ainda não usam aprendizado incremental do Sistema 1.
- **Solução Proposta**: Adicionar dataset e scoring Sistema 1 para roteamento top-k de skills, descarte de mutantes equivalentes, rubrica do `StaffMentorEngine` e loop de *active learning* via telemetria de baixa confiança.
- **Componentes Afetados**: `quality/mutation.py`, `orchestrator/staff_mentor.py`, `eval/scorecard.py`, `telemetry/`, `system_one/`.
- **Complexidade**: Média (M).

---

### 🔹 IMP-0052: Garantia de Ativação em Runtime (Zero Código de Prateleira)
- **Categoria**: `ARCHITECTURE` | `GOVERNANCE` | `ORCHESTRATION`
- **Status**: `VERIFIED` (Ref: `ADR-044`, `PR-CORP-053`, branch `feat/IMP-0052-runtime-reachability-audit`; `RuntimeReachabilityAudit` + 6 tools MCP ativas + gate no hook Stop + Invariante 9 dos 6 elos)
- **Data**: `2026-12-02`
- **Problema / Limitação Atual**: `CapabilityWiringAuditor` (`audit --wiring`) valida apenas elos estáticos (`__all__`, presença em `tests/`, registro em `cli/parser.py`/`cli/main.py` e `PromptRefiner.DOMAIN_KEYWORDS`), sem verificar alcançabilidade real no loop vivo do agente (`.agents/hooks.json`, `mcp/server.py` ativo e `.agents/workflows/`). Auditoria AST direta (excluindo re-exports de `__init__.py`) mostrou que **17 de 42 módulos de domínio** estão fora do loop vivo (ex.: `orchestrator/swarm.py`, `orchestrator/graph.py`, `quality/gate.py`, `quality/mutation.py`, `telemetry/tracer.py`, `quality/storage_cleaner.py`, `mcp/{hub,client,circuit_breaker}.py`, `lora/*`, `system_one/{benchmark,dataset,outlines_engine,repo_extractor,trainer}.py`).
- **Solução Proposta**:
  1. **Trava Mecânica no `CapabilityWiringAuditor` (`RuntimeReachabilityAudit`)**: exigir por análise AST (sem contar `__init__.py` como ponte) que todo módulo em `src/corporate_engineer/` (exceto `cli/`) seja alcançável a partir de `.agents/orchestration/hooks/*.py` (`LIVE_HOOK`), de `_TOOL_SPECS`/handlers ativos de `mcp/server.py` (`LIVE_MCP`, não ocultos por `allow_mutations=False`), ou pertença a uma allowlist explícita e justificada (`OFFLINE_TOOL`).
  2. **Ativação dos Módulos Úteis no Loop Vivo**: expor `swarm_consensus` (`SwarmCoordinator` read-only), `mutation_test` (`MutationTestingEngine` sandboxed) e `pipeline_checkpoint` (`AutonomousEngineeringGraph`) no `CorporateEngineerMCPServer` + workflows (`/review`, `/preflight`, `/test-coverage`); conectar `QualityGateRunner` ao `session_turnover_gate.py`/MCP e instrumentar `hooks_runner.py` + `mcp/server.py` com `AgentTracer`.
  3. **Invariante 9 (6 Elos)**: atualizar `AGENTS.md`, `GEMINI.md` e `.agents/rules/corporate-quality-gate.md` para incluir o elo obrigatório de disparo vivo (Hook / MCP / Workflow).
- **Componentes Afetados**: `quality/wiring_auditor.py`, `models.py`, `mcp/server.py`, `orchestrator/{swarm,graph,hooks_runner}.py`, `quality/{gate,mutation}.py`, `telemetry/tracer.py`, `.agents/{workflows/,rules/,orchestration/hooks/}`, `AGENTS.md`, `GEMINI.md`, `tests/`.
- **Complexidade**: Média-Alta (M-L).
- **Pré-Análise Dialética (2026-12-02)**: `dialectic` (`IMP-0052-RUNTIME-WIRING`, `HIGH`) -> `VERIFIED` (`confidence=0.98`, `CHAOS-001` baseline).
- **Pendência para Retomada (Gate 1)**: ✅ Resolvida em `2026-12-03` — `IMP-0050` mergeado (`PR #50`, `d5f4804`) e destino dos módulos definido: 6 promovidos ao loop vivo (`orchestrator/{graph,swarm}`, `quality/{gate,mutation}`, `telemetry/tracer`, `mcp/hub` + `system_one/{dataset,repo_extractor}` via tools `pipeline_checkpoint`, `swarm_consensus`, `quality_gate`, `mutation_plan`, `hub_prune_tools`, `dataset_extract`) e 8-9 em `DEFAULT_OFFLINE_TOOL_ALLOWLIST` (`lora/*`, `system_one/{trainer,benchmark,outlines_engine}`, `mcp/client`, `quality/storage_cleaner`; `mcp/circuit_breaker` tornou-se vivo via hub).

---

### 🔹 IMP-0054: Verificação Honesta — Red Team por Eixo com Evidência, Suíte em Tiers & Eval Harness Calibrado (ADR-046)
- **Categoria**: `GOVERNANCE` | `QUALITY` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-046`, `PR-CORP-055`, [PR #53](https://github.com/jonatanciamarro/corporate-engineer/pull/53), branch `feat/IMP-0054-honest-verification-and-eval`; 3 frentes + tool `eval_holdout` + CLI `eval-holdout`)
- **Data**: `2026-12-04`
- **Problema / Limitação Atual**: (1) o Red Team atribuía `confidence_score=0.98` fixo no veredito `VERIFIED` e só atacava eixos cujo texto casasse regex — autocertificação do autor; (2) a suíte monolítica rodava a 5% do timeout de 300s no `pre-push` local, barrando pushes; (3) os claims de acurácia do Sistema 1 (70% vs 42.5%) vinham de avaliação ad-hoc de 40 amostras, sem baseline de maioria, ECE ou relatório reproduzível.
- **Solução Proposta**:
  1. **Red Team por eixo obrigatório**: veredito finito por `CONCURRENCY`/`FAULT_TOLERANCE`/`PRIVILEGE_MCP`/`NETWORK_TIMEOUTS`/`DATA_INTEGRITY` (`VULNERABLE`/`MITIGATED`/`NON_APPLICABLE`/`UNKNOWN`), confiança derivada da cobertura (`0.2 × eixos com veredito definitivo`), aviso `[SELF-CERTIFICATION RISK]` em cobertura fina, juiz independente injetável (`judge_engine`) e evidência objetiva via `dialectic --evidence-from-git`.
  2. **Suíte em tiers**: marker `slow` aplicado por `tests/suite_tiers.py` aos 20 arquivos E2E/pipeline medidos; `QualityGateRunner.run_tests(marker=...)` + `audit --test-marker`; hook `pre-push` roda smoke (`-m "not slow"`) com `CORP_TEST_TIMEOUT=900`; CI ganha job espelho `slow-tier`.
  3. **Eval harness calibrado**: `eval/holdout.py` com accuracy por engine, baseline majority sempre presente, ECE em 10 bins (`CalibrationBin`), split congelado com SHA-256, skip estruturado de ONNX quando não há pesos locais; CLI `eval-holdout [--engines ...] [--split ...]` persiste relatório em `data/evals/` (git-ignored) e tool MCP read-only `eval_holdout`.
- **Componentes Afetados**: `orchestrator/adversarial.py`, `quality/gate.py`, `quality/git_hooks_installer.py`, `eval/holdout.py`, `cli/commands/evaluation.py`, `mcp/server.py`, `models.py`, `prompt/refiner.py`, `tests/{suite_tiers,conftest}.py`, `tests/test_{imp0054_honest_verification,holdout,evaluation}.py`, `.github/workflows/ci.yml`, `pyproject.toml`.
- **Complexidade**: Média-Alta (M-L).
- **Evidências (2026-12-06)**: smoke `348 passed in 85.33s`; suíte completa `547/547 PASS`; Ruff `0` (236 arquivos), Mypy `0` (132 arquivos), secrets `0`, `audit --wiring` + reachability estrito PASS (`45` módulos: `24 LIVE_HOOK` + `13 LIVE_MCP` + `8 OFFLINE_TOOL`); eval no split congelado (40 casos): ONNX `42.5%` (ECE `0.608`) vs majority `30.0%` vs heurístico `20.0%`.
- **Follow-up pós-merge (PR #53)**: `audit --strict` sem marker passou de 300s para `DEFAULT_FULL_SUITE_TIMEOUT_SECONDS = 900.0` (evita falso FAIL determinístico, pois a suíte leva ~326s); o teste do hook `proactive_advisor` passou de `timeout=15` para `HOOK_TEST_TIMEOUT_SECONDS = 60.0` (medição fria 5–7s; estourava com pytest + audit em paralelo). TDD: `test_audit_strict_budget_covers_full_suite` + `test_hook_subprocess_budget_tolerates_cold_start`; documentado em `ADR-046 §5`; verificação final da correção: `549/549 PASS` em `368.07s` e smoke `350/350` em `122.48s` ([PR #54](https://github.com/jonatanciamarro/corporate-engineer/pull/54)).
- **Pendência para Retomada**: split ampliado do `RepoDatasetExtractor(max_commits=2000)` permanece opcional (o corpus versionado `all/train/val` já é parametrizável via `--split`), assim como denylist `CLI_ONLY` para módulos novos.

### ?? IMP-0055: Plugin OpenCode como Raiz Adicional do Runtime Reachability Audit (Elimina Auto-Referência)

- **Status**: `VERIFIED` (Ref: `ADR-047 §4.1`, `PR #57` — merge `dee7d02`; `RuntimeReachabilityAudit` une hooks despachados por `.agents/hooks.json` e por `.opencode/plugins/corp-pipeline/index.js`)
- **Problema**: o audit tomava `hooks.json` como única raiz de hooks; como nenhum harness o consumia até o `ADR-047`, a prova de "código vivo" era auto-referente (um registro válido só se alguém o executa).
- **Solução**: `_opencode_plugin_hook_names()` extrai os nomes despachados no plugin (regex `dispatch(<root>, "<hook>")`) e `_hook_roots()` usa a união com os do `hooks.json`. Hook vivo por qualquer um dos dois caminhos conta como `LIVE_HOOK`; hook sem nenhum despacho continua órfão.
- **Componentes Afetados**: `quality/wiring_auditor.py` (`RuntimeReachabilityAudit.opencode_plugin_path`), `tests/test_runtime_reachability_audit.py`.
- **Complexidade**: Baixa (S).
- **Evidências (2026-12-06)**: TDD `RED → GREEN` (`test_opencode_plugin_is_a_reachability_root` + `test_hook_without_any_dispatch_root_remains_orphan`); 12/12 nos dois arquivos alvo; repositório real `passed=True` (`45` módulos: `24 LIVE_HOOK` + `13 LIVE_MCP` + `8 OFFLINE_TOOL`, zero CLI-only/órfãos); Ruff `0`, Mypy `0`.

### ?? IMP-0056: Qualidade do Sistema 1 - Diagnóstico Instrumentado (AUC/Matriz/Brier), Alinhamento Treino×Avaliação & Retreino Condicionado (ADR-048)

- **Status**: `VERIFIED` (Ref: `ADR-048`, `PR #58` — merge `533b589`; [PLAN-IMP-0056](docs/plans/PLAN-IMP-0056-system-one-quality.md); Fases A+B aprovadas no Gate 1)
- **Problema**: o ONNX, motor padrão de decisão rápida do framework, marcava `42.5%` no holdout (`ADR-042` não reproduzia 70%), com confiança anti-correlacionada (bin `[0,0.1)` com 82% de acerto).
- **Solução**: `EngineEvalStats` ganhou `tp/fp/tn/fn`, `roc_auc`, `brier_score` e `orientation_warning` (AUC<0.5); `EvalReport.excluded_non_applicable`; `run_default_evaluation` avalia risk engines e o baseline só em casos respondíveis (`target in {None, risk_assessment}`). Causa-raiz: o holdout era multi-tarefa e o harness pontuava casos de commit/roteamento com a pergunta binária de risco (teto teórico 50%).
- **Componentes Afetados**: `models.py` (`EngineEvalStats`, `EvalReport`), `eval/holdout.py`, `tests/test_holdout.py`.
- **Complexidade**: Média (M).
- **Evidências (2026-12-06)**: TDD `RED → GREEN` (AUC/Brier/matriz, sinal invertido e caos concorrente 8 threads); ONNX honesto no holdout `85%` (17/20, AUC `0.969`, ECE `0.596`) vs maioria `60%` vs heurística `40%`; validação AUC `0.942` / `95.2%`.
- **Pendência para Retomada**: calibração Platt/isotônica na validação (ECE `0.596`) e eventual ajuste de threshold requerem nova aprovação explícita antes de mudar a semântica viva.

---

### 🔹 IMP-0057: Comando Universal `/sysinit` & Wake-Up Real Multi-Harness (`ADR-050`)
- **Categoria**: `ORCHESTRATION` | `AUTOMATION` | `CAPABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-050`, `PR #60` — merge `cc891bf`, `PR-CORP-057.md`, branch `feat/IMP-0057-universal-sysinit`)
- **Data de Descoberta**: 2026-12-06
- **Problema / Limitação Atual**: A inicialização do framework depende de hooks passivos específicos por harness (`.agents/hooks.json` para Antigravity, `.opencode/plugins/corp-pipeline/index.js` para OpenCode), que falham silenciosamente após reinícios do servidor ou são ignorados em outros harnesses (Claude Code, Codex, etc.). Além disso, `session_start.py` apenas extrai texto da tabela do `state.md` sem sondar se `.venv`, ONNX, hooks e servidor MCP estão realmente operacionais.
- **Solução Implementada**: `UniversalSysInitEngine` (`orchestrator/sysinit.py`) + DTOs `_FrozenDTO` (`SysInitProbeStatus`, `SysInitCheckResult`, `SysInitReport` em `models.py`) executando 6 sondas reais (`state_and_git`, `environment_doctor`, `onnx_nli_probe`, `mcp_stdio_handshake` com cleanup de árvore de processo em `finally` e detecção de cache stale, `fast_quality_gate`, `harness_adapters`); CLI `sysinit` (`cli/commands/sysinit.py`, `SAFE_LOCAL` `--fix` padrão), tool MCP read-only `sysinit_probe` (`fix=False`, `mutating=False`), domínio `sysinit` em `ContextAwarePromptRefiner`, exports `__all__`, e adaptadores `.agents/workflows/sysinit.md`, `.opencode/commands/sysinit.md`, `.claude/commands/sysinit.md`, `CLAUDE.md`, `AGENTS.md`, `GEMINI.md` + atualização de `workflow-registry.md`/`capability-registry.md`/`tool-registry.md`.
- **Componentes Afetados**: `.agents/workflows/sysinit.md`, `src/corporate_engineer/cli/commands/`, `src/corporate_engineer/mcp/server.py`, `src/corporate_engineer/quality/doctor.py`, `src/corporate_engineer/prompt/refiner.py`, `tests/`.
- **Complexidade**: Média (M).

---

### 🔹 IMP-0058: Anti-Theater Reality Audit & Verificador Automático de Contrato Harness-Handler (Sprint 1)
- **Categoria**: `QUALITY` | `RELIABILITY` | `GOVERNANCE`
- **Status**: `VERIFIED` (Ref: `ADR-051`, `PR-CORP-058.md`, branch `feat/IMP-0058-anti-theater-sprint-1`; Pre-Flight 2026-12-09 verde: smoke 433 PASS, Ruff 0, Mypy 0, `audit --reality` PASS, `audit --wiring --strict` PASS)
- **Data de Descoberta**: 2026-12-06 (Auditado em 2026-12-08)
- **Problema / Limitação Atual**: `RuntimeReachabilityAudit` (`IMP-0052`/`IMP-0055`) comprova apenas alcançabilidade AST (que um hook ou tool MCP importa/chama um módulo), mas **não garante entrega de efeito real no harness**. Auditoria direta identificou lacunas teatrais concretas:
  1. **Mismatch de payload no OpenCode plugin vs handlers Python**: `.opencode/plugins/corp-pipeline/index.js` enviava `{"tool": "write", "input": ...}` (corrigido em 2026-12-07 via `toHookPayload`), porém `MultiEdit` (`edits[]`) ainda passa texto vazio em OpenCode e `harness_hook.py` (Claude/Codex), e `.agents/hooks.json` não cobre comandos shell/bash no Antigravity.
  2. **Fail-open, `Stop` consultivo e redundância nos hooks**: `pre_tool_security_guard.py`, `harness_hook.py` e o plugin OpenCode fazem fail-open (`allow`/`null`) em erro/timeout; `session_turnover_gate.py` (`Stop`) sempre retorna `{}`/`exit 0`, não checa sync de `state.md` nem branch sem push e escreve só em `stderr` (descartado por `harness_hook.py`); `session_start.py` lê métricas antigas do `state.md` sem validação; `hooks_runner.py` duplica trabalho (`Refiner`/`_pipeline_preview`) e silencia falhas no preview antes de truncar a 300 chars.
  3. **Auditoria de wiring permissiva & sandbox Windows**: `CapabilityWiringAuditor` aceita qualquer menção AST de nome como `has_test` e deixa `orphan_symbols` vazio; `test_storage_cleaner_rejects_symlinks_in_is_path_safe_and_clean_target` falha com `WinError 1314` e `test_agent_tracer_async_context_isolation` trava em `asyncio.run` no sandbox Windows.
- **Solução Proposta (Sprint 1)**: Implementar o **Anti-Theater Reality Verifier** (`audit --reality`), fechar `MultiEdit` e política fail-closed nos hooks, transformar `session_turnover_gate.py` (`Stop`) e `session_start.py` em verificadores reais sem descarte de `stderr`, remover redundância/silenciamento de `hooks_runner.py`, endurecer `CapabilityWiringAuditor` e proteger testes sensíveis a privilégio/IOCP do sandbox sem mascarar falhas reais.
- **Componentes Afetados**: `src/corporate_engineer/quality/tool_security_guard.py`, `src/corporate_engineer/quality/tool_auto_healer.py`, `.agents/orchestration/hooks/*`, `.opencode/plugins/corp-pipeline/index.js`, `.agents/hooks.json`, `src/corporate_engineer/orchestrator/hooks_runner.py`, `src/corporate_engineer/quality/wiring_auditor.py`, `src/corporate_engineer/cli/commands/quality.py`, `tests/`.
- **Complexidade**: Média (M).

---

### 🔹 IMP-0059: Skill `o-que-voce-faria`, Subagente `frontier-staff-advisor` & Automação nos Gates 1 e 2 (ADR-049)
- **Categoria**: `ORCHESTRATION` | `CAPABILITY` | `GOVERNANCE`
- **Status**: `VERIFIED` (Ref: `ADR-049`, `PR #59` — merge `31acccd`, `PR-CORP-056.md`, branch `feat/IMP-0059-frontier-advisor-gates`)
- **Data de Descoberta**: 2026-12-06
- **Solução Implementada**: Instalada skill `DAILY` `.agents/skills/o-que-voce-faria/` (`23 DAILY / 310 LIBRARY`), criado subagente `.agents/agents/frontier-staff-advisor.md`, implementado `FrontierStaffAdvisorEngine` (`orchestrator/frontier_advisor.py`) + DTOs `_FrozenDTO` em `models.py`, e acoplado automaticamente nos Gates 1 e 2 de `AutonomousEngineeringGraph`, `PreInvocation` (`ADV:`), `SwarmCoordinator`, MCP `frontier_advise`, CLI `gate-advise`, `ContextAwarePromptRefiner` e regras `corp-pipeline`.
- **Evidências (2026-12-06)**: Pre-Flight `576/576 PASS`, Ruff `0` (`247`), Mypy `0` (`138`), `0` secrets, `audit --wiring` `59/59 PASS` + reachability `46` (`25 LIVE_HOOK + 13 LIVE_MCP + 8 OFFLINE_TOOL`).

---

### 🔹 IMP-0060: Dialética Adversarial Real & Anti-Auto-Certificação (Sprint 2)
- **Categoria**: `SECURITY` | `RELIABILITY` | `ORCHESTRATION`
- **Status**: `VERIFIED` (Ref: `ADR-055`, `PLAN-IMP-0060-adversarial-anti-self-certification.md`, branch `feat/IMP-0060-adversarial-anti-self-certification`; Pre-Flight 2026-12-09: smoke 467 PASS, Ruff 0, Mypy 0, `audit --reality` PASS, `audit --wiring --strict` PASS)
- **Data de Descoberta**: 2026-12-08
- **Problema / Limitação Atual**: `AdversarialLoopCoordinator` (`orchestrator/adversarial.py`) opera com `enable_semantic_judge=False` por padrão, usa `_THREAT_RULES` majoritariamente em português (planos em inglês caem em `UNKNOWN` e retornam `VERIFIED` com `confidence=0.0`), e `ArchitectureTranscender.transcend()` gera templates fixos com as mesmas palavras-chave buscadas por `re_verify()`, garantindo auto-certificação determinística na iteração 1. Além disso, `ChaosTestCase` contém apenas texto descritivo sem execução.
- **Solução Proposta (Sprint 2)**: Regras bilíngues (PT/EN) + análise AST estrutural, ativação padrão do juiz semântico (`ONNXNLIDecisionEngine` quando disponível com fallback explícito), separação estrita entre proposta de hardening e oráculo de re-verificação, proibição de `VERIFIED` com 5/5 `UNKNOWN`, e execução/geração verificável de `ChaosTestCase`.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/adversarial.py`, `src/corporate_engineer/models.py`, `src/corporate_engineer/cli/commands/orchestrator.py`, `src/corporate_engineer/mcp/server.py`, `tests/`.
- **Complexidade**: Média (M).

---

### 🔹 IMP-0061: Swarm Real & MCP Hub Conectado sem Stubs (Sprint 3)
- **Categoria**: `ARCHITECTURE` | `CAPABILITY` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-056`, `PLAN-IMP-0061-swarm-real-mcp-hub.md`, branch `feat/IMP-0061-swarm-real-mcp-hub`; Pre-Flight 2026-12-09: smoke 481 PASS, Ruff 0, Mypy 0, `audit --reality` PASS, `audit --wiring --strict` PASS)
- **Data de Descoberta**: 2026-12-08
- **Problema / Limitação Atual**: `MCPEnterpriseHub.load_config()` (`mcp/hub.py`) registra `_default_handler` stub (`{"status": "ok"}`) sem conectar `StdioMCPClient` ou `RemoteMCPSSEClient`. No `SwarmCoordinator` (`orchestrator/swarm.py`), `role_executor=None` faz papéis centrais (`tdd-guide`, `build-error-resolver`, `refactor-cleaner`) retornarem `SKIPPED`, 5 de 6 analisadores determinísticos ignoram `prompt` e o hub do swarm começa vazio.
- **Solução Proposta (Sprint 3)**: Conectar transportes reais (stdio/SSE/in-process) no `MCPEnterpriseHub` (falhando explicitamente sem transporte válido em vez de retornar stub `ok`), respeitar escopo do `prompt` nos analisadores do `SwarmCoordinator`, habilitar `role_executor` real plugável e expor transparência entre `AGENT_EXECUTED`, `STATIC_PROXY` e `SKIPPED` no consenso.
- **Componentes Afetados**: `src/corporate_engineer/mcp/hub.py`, `src/corporate_engineer/mcp/client.py`, `src/corporate_engineer/orchestrator/swarm.py`, `src/corporate_engineer/models.py`, `src/corporate_engineer/cli/commands/orchestrator.py`, `tests/`.
- **Complexidade**: Alta (L).

---

### 🔹 IMP-0062: Orquestrador Principal Honesto & Loop Real de Execução (Sprint 4)
- **Categoria**: `ARCHITECTURE` | `ORCHESTRATION` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-057`, `PLAN-IMP-0062-honest-orchestrator-loop.md`, branch `feat/IMP-0062-honest-orchestrator-loop`; Pre-Flight 2026-12-10: smoke 493 PASS, Ruff 0, Mypy 0, `audit --reality` PASS, `audit --wiring --strict` PASS)
- **Data de Descoberta**: 2026-12-08
- **Problema / Limitação Atual**: `AutonomousEngineeringGraph` (`orchestrator/graph.py`) auto-aprova Gates 1 e 2 quando `gate_handler=None` (ignorando até `DENY` do `FrontierStaffAdvisor`), `step_tdd()` apenas registra string em `test_files` sem rodar teste RED, `dry_run=True` + `strict_audit=False` retorna `status="SUCCESS"` cosmético, não existe retry real `AUDIT -> IMPLEMENT` apesar do diagrama FSM, e `execute_step()`/`ExecutionGraph` permanecem stubs/mortos.
- **Solução Proposta (Sprint 4)**: Tornar Gates 1/2 fail-closed por padrão (exigindo handler ou `--auto-approve-gates` explícito), executar validação RED real no `step_tdd()`, retornar `DRY_RUN_SIMULATED` explícito em `dry_run`, implementar retry `AUDIT -> IMPLEMENT` (teto 3 tentativas) e eliminar/substituir stubs mortos (`execute_step`, `ExecutionGraph`).
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/graph.py`, `src/corporate_engineer/models.py`, `src/corporate_engineer/cli/commands/orchestrator.py`, `src/corporate_engineer/mcp/server.py`, `tests/`.
- **Complexidade**: Alta (L).

---

### 🔹 IMP-0063: Aceleração da Suíte Pytest sem Perda de Qualidade (ADR-052)
- **Categoria**: `EFFICIENCY` | `OPTIMIZATION` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-052`, `PR-CORP-059.md`, `PR #66` / merge `4f16554`, branch `feat/IMP-0060-test-suite-acceleration`)
- **Data de Descoberta**: 2026-12-06
- **Problema / Limitação Atual**: A suíte integral havia atingido `657.99s` (`587` testes) e o smoke `102.60s` (`379` testes), com `95.7%` do custo de `run_pipeline()` preso em recargas e chamadas redundantes do modelo ONNX DeBERTa em CPU, além de `rglob` não-podado percorrendo `.venv/`, gravação `O(N^2)` do cache AST, ausência de paralelismo e sub-sandboxes sem calibração de tier.
- **Solução Implementada**: Cache em processo thread-safe (`threading.RLock`) em `ONNXNLIDecisionEngine` com invalidação por path resolvido/`size`/`mtime_ns`/identidade de loader + kill-switch `CORP_DISABLE_ONNX_CACHE` + `clear_onnx_runtime_cache()` exportada e limite de `1` thread intra/inter-op sob `pytest-xdist`; eliminação da dupla chamada `refiner.refine()` em `graph.py` via `anticipate_with_spec()` e injeção `self._router`; `os.walk` podado em `scorecard.py`, `impact.py` e `fixer.py`; escrita atômica + batch + isolamento `PYTEST_XDIST_WORKER` em `CachedASTCodebaseIndexer`; sufixo único em `persist_eval_report()`; `pytest-xdist` em `pyproject.toml`/`gate.py`/`audit --workers`/`pre-push`/`ci.yml`; recalibração de `tests/suite_tiers.py` + canários ONNX reais 100% preservados.
- **Evidências (`2026-12-08`)**: Smoke `-m "not slow" -n auto --dist loadgroup` caiu de `102.60s` (`379`) / `103.63s` (`405/407`) → **`30.17s`** (`44.88s` cold, **`424/424 PASS`**); Suíte completa pós-merge (`c66740b`) com `--cov=src` (`87%`) caiu de `657.99s` (`587` sem cov) → **`201.27s`** (`644/644 PASS`); Ruff `0` (`268`), Mypy Win/Linux `0` (`146`/`75`), secrets `0`, `audit --wiring --strict` (`62/62` wiring, `48/48` reachability) em [PR-CORP-059](docs/pull_requests/PR-CORP-059.md) e `state.md`.
### 🔹 IMP-0064: PhaseContractAuditor — Contrato Executável de Ordem de Fases & Pré-Condições de Gate
- **Categoria**: `QUALITY` | `GOVERNANCE` | `RELIABILITY`
- **Status**: `VERIFIED` ([ADR-054](docs/adr/ADR-054-phase-contract-auditor.md))
- **Data de Descoberta**: 2026-12-09
- **Problema / Limitação Atual**: A ordem da Fase 0 (`refiner -> contexto -> o-que-voce-faria`), a sequência `o-q-v-f -> mentor` e as pré-condições de Gate (ex.: Gate 2 só depois de `audit_passed`) viviam apenas em prosa e testes pontuais. Reordenações ou regressões silenciosas (como o Gate 2 avaliado antes da auditoria) passavam pelos portões verdes.
- **Solução Proposta**: Criar em `quality/` o `PhaseContractAuditor` com (1) contrato declarativo `PHASE_CONTRACTS` (fase → ordem obrigatória de motores + pré-condições proibidas), (2) `PhaseEventRecorder` em `ContextVar`/spans do `AgentTracer` gravando `(fase, motor, sequência)`, (3) auditoria `audit --phases` e tool MCP read-only `phase_contract`, e (4) teste CI genérico que falha em qualquer violação de contrato. Requer os 6 elos de auto-wiring (contrato Pydantic, `__all__`, subparser, refiner, wiring audit e disparo vivo em hook/MCP).
- **Componentes Afetados**: `src/corporate_engineer/quality/`, `src/corporate_engineer/orchestrator/{anticipator,graph,hooks_runner}.py`, `src/corporate_engineer/models.py`, `src/corporate_engineer/cli/commands/quality.py`, `src/corporate_engineer/mcp/server.py`, `.agents/orchestration/`, `tests/`.
- **Evidência**: `tests/test_phase_contract_auditor.py` (10 testes), smoke **451 passed**, Ruff `0`, Mypy `0`, `audit --wiring --strict` PASS (`phase_contract` em `connected_modules`), MCP com 22 tools read-only.
- **Complexidade**: Média (M).

### 🔹 IMP-0065: Auto-Pipeline Enforcement — Contratos Executáveis para Fases, Gates e Registros
- **Categoria**: `GOVERNANCE` | `ORCHESTRATION` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-058`, `PLAN-IMP-0065-auto-pipeline-enforcement.md`, branch `feat/IMP-0065-auto-pipeline-enforcement`; Pre-Flight 2026-12-10: smoke 509 PASS, full 732 PASS, Ruff 0, Mypy 0, `audit --reality` PASS, `audit --wiring --strict` PASS)
- **Data de Descoberta**: 2026-12-09
- **Problema / Limitação Atual**: O protocolo Corp-Pipeline (`Fase 0 -> 1 -> 1.5 -> 1.6 -> 1.7 -> Gate 1 -> TDD -> Pre-Flight -> Gate 2 -> PR`) depende de o agente "lembrar" das skills no contexto. `grill-me_v2`, `plan_v2`, geração de ADR, decisão de Gates, TDD e abertura de PR não têm contrato executável; o `PhaseContractAuditor` audita a ordem, mas não dirige nem bloqueia. Nesta sessão isso já produziu: commit em branch errada, colisão de numeração de ADR, registro de integração mentindo (`StdioMCPClient` inexistente) e `state.md` defasado.
- **Solução Proposta (recorte inicial aprovado)**:
  1. Bloquear commit em `main`/`master` e exigir branch `feat|fix|docs|perf|.../<slug>` (pre-commit).
  2. Validar Conventional Commits (commit-msg).
  3. Exigir `docs/pull_requests/PR-CORP-*.md` atualizado e branch pushada antes de `gh pr create` (pre-push / `pr_automator`).
  4. `Stop` bloqueia quando `state.md` divergir da branch ou as métricas forem mais antigas que o último commit.
  5. `audit --docs`: numeração única de ADR, seções obrigatórias, status `Proposto -> Aceito` após Gate, e registros (`.agents/orchestration/`) validados contra o AST real.
  6. Reachability de `.agents`: toda skill `DAILY`, subagente e comando referenciado por workflow/hook/CLI.
- **Componentes Afetados**: `.agents/orchestration/hooks/`, `src/corporate_engineer/quality/`, `src/corporate_engineer/cli/commands/quality.py`, `src/corporate_engineer/mcp/server.py`, `src/corporate_engineer/orchestrator/graph.py`, `models.py`, `tests/`.
- **Complexidade**: Alta (L).

### 🔹 IMP-0066: Dialética Orientada a Evidência (proposta)
- **Categoria**: `SECURITY` | `RELIABILITY` | `ORCHESTRATION`
- **Status**: `VERIFIED` (Ref: `ADR-059`, `PLAN-IMP-0066-evidence-driven-dialectic.md`, `PR #75`, branch `feat/IMP-0066-evidence-driven-dialectic`; Pre-Flight 2026-12-10: smoke 525 PASS, full 748 PASS, Ruff 0, Mypy 0, `audit --reality` PASS, `audit --wiring --strict` PASS)
- **Problema / Limitação Atual**: `ArchitectureTranscender.transcend()` usa um dicionário fixo de templates e o `re_verify()` valida o texto da própria proposta; a rodada 2 repete os mesmos templates sem evidência nova, tornando o loop 1.6→1.7 determinístico e incapaz de convergir de forma honesta.
- **Solução Proposta**: hardening como prova executável (teste RED/AST por vulnerabilidade), oráculo baseado em artefatos (resultado de teste, AST do diff, git), grafo de evidência tipado, curto-circuito quando não há evidência nova e juiz NLI apenas como filtro de falso positivo (nunca elevando para `VERIFIED`).
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/adversarial.py`, `src/corporate_engineer/models.py`, `src/corporate_engineer/mcp/server.py`, `src/corporate_engineer/cli/commands/orchestrator.py`, `tests/`.
- **Complexidade**: Alta (L).

### 🔹 IMP-0067: Swarm Ativo nos Gates (proposta)
- **Categoria**: `ORCHESTRATION` | `CAPABILITY` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-060`, `PLAN-IMP-0067-swarm-active-gates-ecc.md`, `PR #76` / merge `944697a`, branch `feat/IMP-0067-swarm-active-gates-ecc`; Pre-Flight 2026-12-10: full 761 PASS, Ruff 0, Mypy 0, `audit --wiring --strict` PASS)
- **Problema / Limitação Atual**: o `SwarmCoordinator` só é instanciado pela CLI `swarm` e pela tool MCP `swarm_consensus`; nunca participa do pipeline principal, então o usuário jamais o vê ativo.
- **Solução Proposta**: nos Gates 1/2, executar fan-out multi-perspectiva (architect, security-reviewer, tdd-guide) com `role_executor` real, anexando o consenso ao advisory do Gate; papel `SKIPPED` nunca aprova. Expor no relatório de execução.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/graph.py`, `src/corporate_engineer/orchestrator/swarm.py`, `src/corporate_engineer/models.py`, `tests/`.
- **Complexidade**: Média (M).

### 🔹 IMP-0068: Conteúdo Contextual do Staff Mentor (proposta)
- **Categoria**: `CAPABILITY` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-038`, [PR #100](https://github.com/jonatanciamarro/corporate-engineer/pull/100) / merge `8e7b077`; analogia/dicas/quiz derivadas do AST do alvo via `_scan_target_facts`, com `context_source` rotulando `ast` vs `template`; Pre-Flight 2026-12-12: `audit --strict` PASS [807 coletados], Ruff `0`, Mypy `0` [184], secrets `0`, wiring **PASS**)
- **Problema / Limitação Atual**: os briefs do `StaffMentorEngine` repetem a mesma analogia, dicas e banca independentemente do tópico, aparentando template.
- **Solução Proposta**: derivar analogia, dicas e quiz do domínio detectado, do AST do alvo e do risco; template apenas como fallback explícito e rotulado.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/staff_mentor.py`, `src/corporate_engineer/models.py`, `tests/`.
- **Complexidade**: Média (M).

---

### 🔹 IMP-0069: Orçamento Estrutural com Ratchet (`ruff` C901/PLR + verificador AST no Quality Gate)
- **Categoria**: `QUALITY` | `GOVERNANCE`
- **Status**: `VERIFIED` (Ref: `ADR-061`, [PR #78](https://github.com/jonatanciamarro/corporate-engineer/pull/78) / merge `09d997c`; Pre-Flight 2026-12-11: full **772 passed**, Ruff `0`, Mypy `0` [158], secrets `0`, wiring strict **PASS**, reachability `51` módulos `0` órfãos, `audit --structure` **PASS**)
- **Data de Descoberta**: 2026-12-10
- **Problema / Limitação Atual**: o `pyproject.toml` não impõe teto de complexidade, tamanho de função ou número de métodos. Hoje há arquivos de 1.299–1.672 LOC, classes com 43 métodos e funções de 557 LOC, e nada impede que cresçam.
- **Solução Proposta**: ativar `mccabe` (`C901 max-complexity=10`) e `pylint` (`PLR0915=60`, `PLR0912=12`, `PLR0904=20`) no ruff e adicionar um verificador AST ao `QualityGateRunner` (arquivo FAIL > 800 LOC, função FAIL > 120 LOC, classe FAIL > 15 métodos) com DTOs `StructuralBudgetViolation`/`StructuralBudgetReport`, baseline em `.agents/orchestration/structural-budget-baseline.json` (ratchet) e regra "arquivo no baseline não pode crescer".
- **Benefícios Esperados**: contenção mecânica da degradação estrutural; código novo já nasce dentro do teto sem forçar um big-bang.
- **Componentes Afetados**: `pyproject.toml`, `src/corporate_engineer/quality/gate.py`, `src/corporate_engineer/models.py`, `src/corporate_engineer/cli/commands/quality.py`, `src/corporate_engineer/mcp/server.py`, `src/corporate_engineer/prompt/refiner.py`, `tests/`.
- **Complexidade**: Média-Alta (M-L).
- **Riscos**: baseline mascarar piora em arquivos já acima do teto (mitigado pela regra de não-crescimento); falsos positivos de complexidade em dispatch legítimo (calibrar no primeiro ciclo).
- **Critérios de Aceite**: `audit --structure` retorna `passed=False` para violação nova e `passed=True` para o baseline; tool MCP read-only `structure_audit`; domínio `quality` no refiner; 6 elos conectados (ou `OFFLINE_TOOL` justificado); TDD com RED→GREEN em `tests/`.

---

### 🔹 IMP-0070: Decomposição do `orchestrator/graph.py` (fases de `run_pipeline` em step executors)
- **Categoria**: `MAINTAINABILITY` | `ARCHITECTURE`
- **Status**: `VERIFIED` (Ref: `ADR-061`, [PR #80](https://github.com/jonatanciamarro/corporate-engineer/pull/80) / merge `f836ac4` + [PR #82](https://github.com/jonatanciamarro/corporate-engineer/pull/82) / merge `72251b4`; entrega parcial: caracterização golden + fases TDD/Gate 1/Gate 2/DELIVER em `graph_phases.py`, `run_pipeline` 557→**67 LOC** nas ondas 2-3 (meta ≤80 do ADR-061 atingida). Pre-Flight 2026-12-12: `audit --strict` PASS, Ruff `0`, Mypy `0` [161], secrets `0`, wiring **PASS**)
- **Data de Descoberta**: 2026-12-10
- **Problema / Limitação Atual**: `AutonomousEngineeringGraph` tem 1.324 LOC e 31 métodos, e `run_pipeline` concentra 557 LOC numa única função misturando orquestração, checkpoints, retry e telemetria. É o maior god object + god function do repo.
- **Solução Proposta**: extrair as fases de `run_pipeline` em step executors que reutilizam os métodos `step_*` já existentes, mantendo a ordem de efeitos colaterais (checkpoint/rollback) e a FSM `PIPELINE_PHASES`/`PIPELINE_TRANSITIONS`. Meta: `run_pipeline` ≤ 80 LOC, classe ≤ 15 métodos, arquivo ≤ 800 LOC.
- **Benefícios Esperados**: pipeline testável por fase; menor blast radius de mudanças no loop principal; leitura acionável do fluxo.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/graph.py`, `tests/`.
- **Complexidade**: Alta (L).
- **Riscos**: mudar silenciosamente a ordem de checkpoint/rollback (o pior modo de falha); mitigado por golden transcripts e Chaos Matrix antes/depois.
- **Critérios de Aceite**: golden transcripts de `RunExecutionReport`/`TraceReport` idênticos nas fases; FSM Mermaid inalterada; suíte completa verde; budget estrutural verde.

---

### 🔹 IMP-0071: Decomposição do `mcp/server.py` (registry de handlers por domínio)
- **Categoria**: `MAINTAINABILITY` | `ARCHITECTURE` | `SECURITY`
- **Status**: `VERIFIED` (Ref: `ADR-061`, [PR #86](https://github.com/jonatanciamarro/corporate-engineer/pull/86) / merge `e318cb6`; `mcp/server.py` 1390→436 LOC, specs em `mcp/tool_specs.py` e handlers por domínio em `mcp/tool_handlers.py`; núcleo de protocolo/dispatch/confinamento preservado com catálogo idêntico. Pre-Flight 2026-12-12: `audit --strict` PASS, Ruff `0`, Mypy `0` [164], secrets `0`, wiring **PASS**)
- **Data de Descoberta**: 2026-12-10
- **Problema / Limitação Atual**: `CorporateEngineerMCPServer` tem 43 métodos e 27 imports internos: protocolo JSON-RPC, dispatch, validação de envelope e todos os `_tool_*` de domínio num único objeto. É a fronteira de confiança do sistema e a maior superfície de dispatch.
- **Solução Proposta**: mover os `_tool_*` para um registry por domínio (quality, orchestrator, system_one, eval, rag, telemetry), mantendo no núcleo apenas protocolo, dispatch e confinamento de path. Meta: núcleo ≤ 300 LOC e ≤ 10 imports internos; paridade do catálogo verificada por contract test.
- **Benefícios Esperados**: cada tool testável isoladamente; menos colisão de imports; menor risco de uma tool nova quebrar o protocolo.
- **Componentes Afetados**: `src/corporate_engineer/mcp/server.py`, `src/corporate_engineer/mcp/`, `tests/`.
- **Complexidade**: Alta (L).
- **Riscos**: quebra do catálogo/contrato JSON-RPC exposto ao harness (mitigado por contract test de `get_capabilities()` antes/depois).
- **Critérios de Aceite**: catálogo de tools idêntico (contagem e nomes); envelope/dispatch validados; alcance de runtime preservado (`LIVE_MCP`); suíte verde.

---

### 🔹 IMP-0072: Decomposição do `models.py` em pacote `models/` por domínio (re-export retrocompatível)
- **Categoria**: `ARCHITECTURE` | `MAINTAINABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-061`, [PR #88](https://github.com/jonatanciamarro/corporate-engineer/pull/88) / merge `c63ade6`; `models.py` 1549 LOC → pacote `models/` com 10 domínios, maior submódulo 459 LOC, superfície pública congelada por golden [122 nomes]. Pre-Flight 2026-12-12: `audit --strict` PASS [785 coletados], Ruff `0`, Mypy `0` [175], secrets `0`, wiring **PASS**, reachability `64` módulos `0` órfãos)
- **Data de Descoberta**: 2026-12-10
- **Problema / Limitação Atual**: 1.492 LOC e 117 classes DTO num único módulo importado por 48 módulos. Qualquer extensão de DTO mexe no arquivo de maior fan-in do repo (god module kernel).
- **Solução Proposta**: criar o pacote `models/` com submódulos por domínio (`orchestration`, `mcp`, `system_one`, `quality`, `telemetry`, `lora`, `eval`) e re-export integral no `__init__.py`, preservando todos os imports existentes (`from corporate_engineer.models import X`).
- **Benefícios Esperados**: menores conflitos de merge e blast radius de mudança; localização por domínio; sem quebra de importadores.
- **Componentes Afetados**: `src/corporate_engineer/models.py` → `src/corporate_engineer/models/`, `tests/`.
- **Complexidade**: Média-Alta (M-L).
- **Riscos**: ciclo de import entre submódulos ou perda de símbolo no re-export (mitigado por teste que compara `__all__` e `dir()` antes/depois).
- **Critérios de Aceite**: conjunto de símbolos públicos idêntico ao atual; zero ciclo de import; `RuntimeReachabilityAudit` sem órfãos; suíte verde.

---

### 🔹 IMP-0073: Decomposição do `adversarial.py` (estágios) e do `nli_engine.py` (runtime ONNX × decisão)
- **Categoria**: `MAINTAINABILITY` | `ARCHITECTURE`
- **Status**: `VERIFIED` (Ref: `ADR-061`, [PR #92](https://github.com/jonatanciamarro/corporate-engineer/pull/92) / merge `6478e21`; ambas as metades entregues: `adversarial.py` → 4 módulos por estágio + fachada e `nli_engine.py` 988→522 + `nli_runtime.py` 515 com runtime ONNX em mixin. Pre-Flight 2026-12-12: `audit --strict` PASS [791 coletados], Ruff `0`, Mypy `0` [181], secrets `0`, wiring **PASS**, reachability `68` módulos `0` órfãos)
- **Data de Descoberta**: 2026-12-10
- **Problema / Limitação Atual**: `orchestrator/adversarial.py` tem 1.672 LOC com regras/AST, red team, transcendência, coordenação dialética e Chaos Matrix no mesmo arquivo; `system_one/nli_engine.py` tem 28 métodos misturando sessão/cache/feed ONNX com lógica de decisão.
- **Solução Proposta**: dividir o adversarial em 3 módulos por estágio (regras/AST, red team, coordenação/chaos) mantendo os exports atuais; separar o runtime ONNX (sessão, cache, feed dict) da camada de decisão no NLI. Meta: nenhum arquivo > 800 LOC.
- **Benefícios Esperados**: módulos com responsabilidade única; testes de decisão independentes do runtime ONNX; menor tempo de leitura.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/adversarial.py`, `src/corporate_engineer/system_one/nli_engine.py`, `tests/`.
- **Complexidade**: Média-Alta (M-L).
- **Riscos**: quebra de imports internos (mitigado por re-export nos módulos originais); regressão no probe RED/GREEN.
- **Critérios de Aceite**: imports existentes preservados; probes da dialética e suíte `tests/test_evidence_driven_dialectic.py` verdes; budget estrutural verde.

---

### 🔹 IMP-0074: Rigor Estatístico do Holdout do Sistema 1 (bootstrap CI, McNemar exato, `SealVerdict`) (`ADR-062`)
- **Categoria**: `QUALITY` | `EVALUATION`
- **Status**: `VERIFIED` (Ref: `ADR-062`, [PR #94](https://github.com/jonatanciamarro/corporate-engineer/pull/94) / merge `ca06a85`; Pre-Flight 2026-12-12: `audit --strict` PASS [798 coletados], Ruff `0`, Mypy `0` [182], secrets `0`, wiring **PASS**)
- **Data de Descoberta**: 2026-12-12
- **Problema / Limitação Atual**: o holdout congelado (n=20 respondíveis) reportava só o ponto de acurácia: sem intervalo de confiança, sem teste pareado e com o selo de 70% do `ADR-042` declarado sem incerteza (ONNX 85% vs maioria 60% → p=0.179, não significativo). O `state.md` ainda citava os números pré-`ADR-048` (`42.5%` vs `30%`).
- **Solução Proposta**: `PairedComparison` + `SealVerdict` como DTOs aditivos; `EngineEvalStats.accuracy_ci_low/high` (bootstrap percentil com seed fixa) e `EvalReport.comparisons/seal`; McNemar exato bilateral (stdlib) de cada engine contra `majority_baseline`; veredito conservador do selo (`ci_low > target`).
- **Benefícios Esperados**: claims do Sistema 1 passam a ter incerteza e significância explícitas; regressão vira teste pareado determinístico.
- **Componentes Afetados**: `src/corporate_engineer/models/eval.py`, `src/corporate_engineer/eval/holdout.py`, `src/corporate_engineer/cli/commands/evaluation.py`, `tests/`.
- **Complexidade**: Média (M).
- **Riscos**: bootstrap sensível a seed/iterações (fixados e testados); n=20 continua pequeno (o veredito diz "não" honestamente).
- **Critérios de Aceite**: CI determinístico e coerente; McNemar exato conferido contra tabela binomial; `SealVerdict` distingue claimed de suportado; DTOs retrocompatíveis; split congelado e threshold inalterados.

---

### 🔹 IMP-0075: Split v2 selado do holdout do Sistema 1 (corpus maior com caveat de contaminação) (`ADR-062 §8`)
- **Categoria**: `QUALITY` | `EVALUATION`
- **Status**: `VERIFIED` (Ref: `ADR-062 §8`, [PR #96](https://github.com/jonatanciamarro/corporate-engineer/pull/96) / merge `a54b743`; Pre-Flight 2026-12-12: `audit --strict` PASS [803 coletados], Ruff `0`, Mypy `0` [182], secrets `0`, wiring **PASS**)
- **Data de Descoberta**: 2026-12-12
- **Problema / Limitação Atual**: n=20 respondíveis no v1 deixava o CI largo (`[70%, 100%]`) e o McNemar ONNX×maioria não significativo (`p=0.179`) — dúvida de poder estatístico, não de sinal.
- **Solução Proposta**: `test_v2.jsonl` = `val`+`test` deduplicados (84 casos, 41 respondíveis) com manifest selado (SHA-256, hashes das fontes, `v1_frozen_sha256`, caveat de contaminação) e teste-guarda que falha se o corpus ou o v1 drifarem.
- **Benefícios Esperados**: medir ONNX vs maioria com poder real: `90.2%` `[80%, 98%]` vs `51.2%`, McNemar `p=0.0001` significativo, selo de 70% estatisticamente suportado.
- **Componentes Afetados**: `data/repo_splits/`, `tests/test_split_v2_manifest.py`, `docs/adr/ADR-062`.
- **Complexidade**: Baixa-Média (S-M).
- **Riscos**: `val` pode ter informado seleção/calibração (`ADR-048`) — mitigado pelo caveat explícito e pela preservação do v1 como holdout comparável.
- **Critérios de Aceite**: v2 selado e estável; v1 intocado; v2 ⊇ v1; caveat declarado; harness roda no v2 com baseline de maioria.

---

### 🔹 IMP-0076: Calibração/Threshold do Sistema 1 -- Reavaliação com Evidência (`ADR-063`)
- **Categoria**: `QUALITY` | `EVALUATION`
- **Status**: `VERIFIED` (Ref: `ADR-063`, [PR #98](https://github.com/jonatanciamarro/corporate-engineer/pull/98) / merge `3fe384b`; Pre-Flight 2026-12-12: `audit --strict` PASS [803 coletados], Ruff `0`, Mypy `0` [182], secrets `0`, wiring **PASS**)
- **Data de Descoberta**: 2026-12-12
- **Problema / Limitação Atual**: `ADR-048 §7` avaliou calibração com `n=21` e deixou threshold pendente de aprovação; com o v2 (`n=41`, ECE `0.076`) a decisão podia ser reavaliada com poder real.
- **Solução Proposta**: experimento determinístico (5-fold CV) comparando probabilidade bruta, Platt e isotônica em ECE/Brier/log-loss/AUC, mais varredura de threshold; decisão registrada em ADR.
- **Resultado**: bruto vence todas as proper scoring rules no v2 (ECE `0.076`, Brier `0.092`, log-loss `0.292`, AUC `0.941`); Platt/isotônica pioram out-of-fold; `t=0.5` é o ótimo de accuracy (`0.902`). **Decisão: não alterar.**
- **Benefícios Esperados**: fecha a pendência de calibração/threshold com evidência em duas amostras; zero risco na semântica viva.
- **Componentes Afetados**: `docs/adr/ADR-063`, `state.md`, backlog (nenhum código).
- **Complexidade**: Baixa (S).
- **Riscos**: ECE do v1 (`0.148`) permanece; revisitar se houver retreino.
- **Critérios de Aceite**: decisão documentada com números reproduzíveis; modelo/threshold inalterados; sem regressão na suíte.

---

### 🔹 IMP-0077: Limpeza de artefatos ONNX residuais do Sistema 1 (`ADR-062 §6`)
- **Categoria**: `CLEANUP` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-062 §6`/`§9`, `IMP-0077`, [PR-CORP-080](docs/pull_requests/PR-CORP-080.md), [PR #104](https://github.com/jonatanciamarro/corporate-engineer/pull/104) / merge `c01bd4b`, branch `chore/IMP-0077-onnx-artifact-cleanup`; evidência 2026-12-12: `doctor` HEALTHY 5/5, eval v2 **92.68%** (38/41) / v1 **95%** (19/20), limpeza neutra comprovada com a lista antiga de candidatos, golden de caracterização regenerado e hermetizado (`sysinit` → `skills`, falha pré-existente desde `4861dd0`), Ruff/Mypy/Secrets/Wiring no gate final; Pre-Flight final 2026-12-12: `audit --strict` PASS (811 passed), smoke 588 PASS, Ruff 0 [347], Mypy 0 [186], secrets 0, wiring PASS; CI: `.gitattributes` fixa `eol=crlf` dos splits selados (hash CRLF preservado, falha pré-existente na `main`))
- **Data de Descoberta**: 2026-12-12
- **Problema / Limitação Atual**: a revisão do artefato ([PR-CORP-079](docs/pull_requests/PR-CORP-079.md)) mostrou que `models/model.onnx` (632 MB) é um Qwen2 CausalLM inutilizável para o NLI (rejeitado em `41/41` casos), mas é o 2º candidato de `_DEFAULT_MODEL_CANDIDATES`; `models/generation_config.json` é resíduo Qwen2 enganoso e `system_one_nli_onnx_v2.zip` duplica o Int8 com `config.json` divergente.
- **Solução Proposta**: remover `models/model.onnx` da lista de candidatos; apagar localmente `model.onnx`, `generation_config.json` e o zip; revalidar `doctor` e `eval-holdout`.
- **Benefícios Esperados**: ~750 MB liberados, zero caminho de fallback garantido e nenhum artefato enganoso no diretório de modelos.
- **Componentes Afetados**: `src/corporate_engineer/system_one/nli_runtime.py`, `models/`.
- **Complexidade**: Baixa (S).
- **Riscos**: perda do zip/backup (mitigado: o Int8 vivo é idêntico ao do zip; `model.onnx` pode ser reobtido da origem Qwen externa, se necessário).
- **Critérios de Aceite**: `doctor` HEALTHY e `eval-holdout` idêntico com a lista antiga de candidatos (limpeza neutra; o drift histórico vs `ADR-062 §8` está registrado em `§9` e não é atribuído à limpeza); nenhuma referência remanescente ao CausalLM na lista de candidatos.

---

### 🔹 IMP-0078: Executor LLM do Swarm via Servidor Local do OpenCode (`ADR-064`, supersede `IMP-0053`)
- **Categoria**: `ORCHESTRATION` | `CAPABILITY`
- **Status**: `VERIFIED` (MERGED [PR #106](https://github.com/jonatanciamarro/corporate-engineer/pull/106) / `4f5844c`; Ref: `ADR-064`, branch `feat/IMP-0078-swarm-llm-opencode-gates`; evidência 2026-12-13: sondas ao vivo no servidor local v2.5.1 provaram `POST /api/experimental/generate/text` até o provedor -- `deepseek-v4.1-flash-free` resolve só com `variant:"low"`, demais free resolvem com 429 de quota compartilhada no momento da sonda; TDD `tests/test_swarm_llm_executor.py` RED→GREEN, transporte falso injetável, zero rede nos testes; Pre-Flight 2026-12-13: smoke serial **606 passed** (1 falha pré-existente do golden não-hermético ao artefato ONNX, provada por A/B com/sem artefato), Ruff `0` [351], Mypy `0` [188], secrets `0`, wiring/structure/contracts PASS; sonda CLI `--llm` ao vivo degradou por 429 com fallback rotulado `STATIC_PROXY`)
- **Data de Descoberta**: 2026-12-13 (decisão de Gate 1 com o usuário; `IMP-0053` Coarena registrado como `SUPERSEDED` por este item -- ver `ADR-064 §2`)
- **Problema / Limitação Atual**: o `SwarmCoordinator` já disparava nos Gates 1/2, MCP e CLI, mas só com analisadores determinísticos (`STATIC_PROXY`); não existia cliente LLM em `src/` (o `IMP-0053` aguardava aprovação desde 2026-12-03). O usuário usa o plano free do OpenCode: modelo free-tier só responde dentro do OpenCode (Inference API direta com chave retorna 403), logo "ligar uma LLM" exigia o transporte pelo servidor local do harness, não uma chave no Python.
- **Solução Proposta**: `orchestrator/swarm_llm.py` -- settings resolvidas por env (auto dentro da sessão do harness via `OPENCODE_SESSION_ID`, nunca sob pytest; `CORP_SWARM_LLM=1/off` força/mata; `CORP_SWARM_MODEL` default `opencode/deepseek-v4.1-flash-free#low`), transporte `opencode api post /api/experimental/generate/text` via descoberta do CLI empacotado (`shell=False`, timeout clamp 5..120 s), prompt de egress redigido pelo `CanonicalSecretScanner` e limitado (contrato 1200/target 800/evidência 800/tools 800 chars), veredito estruturado com veto determinístico e fallback `STATIC_PROXY` rotulado com `FallbackEvent`; marcadores `LLM:APPROVED|REJECTED` / `FALLBACK_DETERMINISTIC:OK|FAIL` interpretados no `dispatch_task` (retrocompatível com executores legados).
- **Benefícios Esperados**: Gates 1/2 com pareceres LLM reais dentro do harness (plano free, sem credencial no processo), proveniência honesta por tarefa no relatório e no `swarm_outcome` do gate; degradação graciosa para determinístico em 429/404/timeout.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/swarm_llm.py` (novo), `swarm.py`, `graph.py` (extração de `_run_swarm_review`: 1015→981 LOC no baseline), `mcp/tool_handlers.py`, `mcp/tool_specs.py` (`use_llm`), `cli/commands/orchestrator.py` (`--llm/--no-llm`), `models/orchestration.py` (`SwarmLLMSettings`, `SwarmLLMVerdict`), `prompt/refiner.py` (domínio orchestrator).
- **Complexidade**: Média-Alta (M-L).
- **Riscos**: quota free compartilhada com a sessão (429 degrada rotulado, nunca trava); `generate/text` é API experimental V2 (mudança de schema cai no fallback); cada gate paga até 3 chamadas paralelas limitadas por timeout.
- **Critérios de Aceite**: Gate 1/2 automático com LLM quando na sessão do harness; `REJECTED` derruba o consenso; falha de transporte vira `STATIC_PROXY` com evento; sucesso de conteúdo ao vivo retestado após a janela de quota (follow-up do `ADR-064 §5`); suíte verde com transporte falso (zero rede), Ruff/Mypy/Secrets/Wiring 0.

---

### 🔹 IMP-0079: Transporte OpenRouter (opt-in) para o Executor LLM do Swarm (`ADR-064` follow-up)
- **Categoria**: `ORCHESTRATION` | `CAPABILITY`
- **Status**: `VERIFIED` (MERGED [PR #107](https://github.com/jonatanciamarro/corporate-engineer/pull/107) / `b8da755`; branch `feat/IMP-0079-swarm-llm-openrouter`, PR separado após o merge do [PR #106](https://github.com/jonatanciamarro/corporate-engineer/pull/106) `4f5844c`, conforme decisão do usuário em 2026-12-13; Ref: `ADR-065`, [PR-CORP-082](docs/pull_requests/PR-CORP-082.md); evidência 2026-12-13: `tests/test_swarm_llm_openrouter_transport.py` 12 testes RED→GREEN com opener fake (zero rede), executor pré-existente 19/19 no mesmo arquivo, suítes vizinhas verdes; smoke ao vivo pendente de chave no `.env` do usuário; Pre-Flight 2026-12-13: smoke serial **621 passed** (1 falha pré-existente do golden, provada por A/B no PR #106), Ruff `0` [354], Mypy `0` [189], secrets/wiring/structure/contracts PASS)
- **Data de Descoberta**: 2026-12-13
- **Problema / Limitação Atual**: o executor LLM do `IMP-0078` só tem o transporte pelo servidor local do OpenCode, cuja quota free é compartilhada com a sessão do harness (esgotada nas sondas de 2026-12-13). O usuário possui chave de API do OpenRouter, cujo catálogo `:free` (20 req/min; 50 req/dia total no free, 1000/dia com ≥$10 de créditos já comprados) é independente dessa quota.
- **Solução Proposta**: segundo perfil de transporte em `orchestrator/swarm_llm.py`, sem tocar no protocolo de marcadores/veredito/fallback: (1) `SwarmLLMSettings.provider: str = "opencode"` resolvido de `CORP_SWARM_PROVIDER` (valores `opencode|openrouter`; desconhecido -> `opencode`, fail-safe local); (2) chave **nunca no DTO nem em log**: resolvida pelo transporte de `OPENROUTER_API_KEY` do ambiente com fallback para o `.env` do workspace (parse simples `KEY=VALUE`, git-ignored; ambiente tem precedência); (3) `POST https://openrouter.ai/api/v1/chat/completions` via `urllib` stdlib (`shell=False`, sem dependência nova), headers `Authorization: Bearer`, `User-Agent: corporate-engineer-swarm/0.1`, `X-OpenRouter-Title: corporate-engineer`; payload `{model, messages:[{role:"user",content:<prompt>}]}` -- o `_extract_text` atual já entende `choices[0].message.content`; (4) `model` = slug após o prefixo do `model_ref` (ex.: `CORP_SWARM_MODEL=openrouter/meta/muse-ember-1.1:free`; default do perfil `openrouter`: o slug `:free` revalidado no catálogo público `GET /api/v1/models` no momento da implementação -- catálogo rotaciona; em 2026-12-13 havia 11 `:free`, incl. `meta/muse-ember-1.1:free` e `nvidia/nemotron-3.5-*:free`); (5) HTTP 401/402/404/429 viram `SwarmLLMTransportError` (só código/motivo curto, sem corpo com chave) e caem no fallback `STATIC_PROXY` já existente; sem chave com o provedor opt-in, cada chamada falha rotulada (nunca troca de provedor em silêncio).
- **Benefícios Esperados**: segunda quota free independente (OpenRouter) para os pareceres dos gates, sem depender da janela do plano free do OpenCode; egress externo somente com opt-in explícito registrado em env.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/swarm_llm.py`, `src/corporate_engineer/models/orchestration.py` (`SwarmLLMSettings.provider`), atualização pontual da asserção de payload em `tests/test_swarm_llm_executor.py` (modelo passa a viajar como `model_ref` string), `tests/test_swarm_llm_openrouter_transport.py` (novo), `.env.example`, novo ADR (`ADR-065`), `state.md`, doc de PR própria.
- **Complexidade**: Baixa-Média (S-M) (um transporte HTTP stdlib + resolução de chave; protocolo intacto).
- **Riscos**: cota free do OpenRouter é **global por conta** (50 req/dia ≈ 8 runs completos de pipeline com Gate 1+2 × 3 papéis no free sem créditos); churn do catálogo `:free` (slugs aposentados -> `ModelNotFound` -> fallback rotulado); egress para provedor externo só deve ocorrer com o opt-in (privacidade: prompt redigido/limitado como no transporte local).
- **Critérios de Aceite**: sem `CORP_SWARM_PROVIDER=openrouter` o comportamento é byte-idêntico ao `IMP-0078`; com opt-in + chave (env ou `.env`), pareceres vêm do OpenRouter com o mesmo veredito/fallback; ausência de chave/429 degrada rotulado com `FallbackEvent`; testes RED→GREEN com opener/transporte fake (zero rede), chave fictícia montada por concatenação (nunca literal no fonte); Pre-Flight completo; smoke ao vivo somente com a chave do usuário no `.env` dele.

---

### 🔹 IMP-0080: Provedor Genérico OpenAI-Compatible (Coarena) para o Executor LLM do Swarm
- **Categoria**: `ORCHESTRATION` | `CAPABILITY`
- **Status**: `VERIFIED` (MERGED [PR #109](https://github.com/jonatanciamarro/corporate-engineer/pull/109) / `3f24442`; branch `feat/IMP-0080-generic-provider`, após o merge do `IMP-0079`/PR #107; Ref: `ADR-066`, [PR-CORP-084](docs/pull_requests/PR-CORP-084.md); evidência 2026-12-13: `tests/test_swarm_llm_coarena_transport.py` 13 testes RED→GREEN com opener fake (zero rede), suítes do executor 47 passed; auditoria completa prévia verde (hooks 5/5, MCP 24 tools, plugin `node --check`, sysinit/doctor, fases com contratos PASS) e Fase 0 refeita na ordem refiner→contexto→o-que-voce-faria→mentor; Coarena ao vivo retornou HTTP 503 integral (catálogo + chat, 2 tentativas) com fallback rotulado correto -- conteúdo pendente de disponibilidade do provedor, ver `ADR-066 §1`; Pre-Flight 2026-12-13: smoke serial **638 passed** (1 falha pré-existente do golden, provada por A/B no PR #106), Ruff `0` [359], Mypy `0` [191], secrets/wiring/structure/contracts PASS)
- **Data de Descoberta**: 2026-12-13
- **Problema / Limitação Atual**: o `.env` do workspace já contém credenciais Coarena válidas desde 2026-12-03 (`COARENA_API_KEY`, `COARENA_OPENAI_BASE_URL=https://coarena.ai/api/v1`, `COARENA_MODEL=deepseek-v4-1-flash-1017`, validadas nos dois protocolos à época), mas **não existe transporte para elas no código**: o executor LLM do swarm só fala com o servidor local do OpenCode (default) e com o OpenRouter (opt-in do `IMP-0079`). O que falta para a chave Coarena funcionar é um perfil de provedor, não a credencial.
- **Solução Proposta**: generalizar o transporte HTTP do `IMP-0079` para um perfil OpenAI-compatible configurável (sem duplicar a lógica): aceitar `CORP_SWARM_PROVIDER=coarena` (e/ou `openai-compatible` com `CORP_SWARM_BASE_URL` explícita); base URL resolvida de `CORP_SWARM_BASE_URL` > `COARENA_OPENAI_BASE_URL` (env/`.env`, como as demais settings do `IMP-0079`) com default `https://coarena.ai/api/v1` para o perfil coarena; chave `COARENA_API_KEY` resolvida ambiente > `.env` (mesmo helper do `IMP-0079`, fora do DTO/logs); endpoint `POST {base}/chat/completions`, payload `{model, messages:[user]}` com slug = resto do `model_ref` após o prefixo do provedor (defaults a revalidar na implementação: modelo `deepseek-v4-1-flash-1017` do `.env` atual); erros tipados `coarena:http-<code>` caindo no fallback determinístico rotulado já existente (`primary=coarena_generate_text`). Refatoração sugerida: extrair de `default_openrouter_transport` um núcleo `_openai_compatible_transport(payload, settings, *, base_url, api_key, opener)` reutilizado pelos dois perfis.
- **Benefícios Esperados**: a credencial Coarena já presente no `.env` passa a servir aos gates (terceira quota independente); o mesmo perfil cobre qualquer endpoint OpenAI-compatible futuro sem código novo por provedor.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/swarm_llm.py` (generalização do transporte HTTP + resolução de provedor/base/chave), `tests/test_swarm_llm_openrouter_transport.py` (ou arquivo irmão para o perfil coarena), `.env.example`, novo ADR (`ADR-066`) ou adendo ao `ADR-065`, `state.md`, doc de PR própria.
- **Complexidade**: Baixa (S-M) (reuso do transporte do `IMP-0079`; protocolo de veredito/fallback intacto).
- **Riscos**: egress externo somente sob opt-in explícito (mesma regra do `IMP-0079`); limites/catálogo da Coarena podem ter mudado desde a validação de 2026-12-03 -- revalidar endpoint/modelo na implementação (a chave já está no `.env` local, o smoke ao vivo não exige nova credencial); slugs de modelo diferem por provedor (sem prefixo `vendor/` neste caso) -- o parse deve tratar o resto do `model_ref` como slug opaco.
- **Critérios de Aceite**: sem opt-in, comportamento byte-idêntico aos `IMP-0078`/`IMP-0079`; com `CORP_SWARM_PROVIDER=coarena` + chave no `.env`, pareceres vêm da Coarena com o mesmo veredito/fallback; ausência de chave/erro de rede degrada rotulado com `FallbackEvent`; testes RED→GREEN com opener fake (zero rede), chave fictícia montada por concatenação (nunca literal no fonte); Pre-Flight completo; smoke ao vivo usando somente a chave já presente no `.env` do workspace.

---

### 🔹 IMP-0081: Exclusão de `.env` Locais do Secret Scan de Diretório
- **Categoria**: `SECURITY` | `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #108](https://github.com/jonatanciamarro/corporate-engineer/pull/108) / `f609f2b`; branch `docs/IMP-0080-generic-provider-registry` -- junto do registro do `IMP-0080`, por necessidade imediata: com a chave OpenRouter no `.env` (configuração do `IMP-0079`), todo pre-flight/hook passou a reprovar o workspace; evidência 2026-12-13: `tests/test_secret_scanner_dotenv_exclusion.py` 4 testes RED→GREEN, script standalone PASS com a chave real presente, smoke ao vivo do swarm `LLM:APPROVED`/`AGENT_EXECUTED` via OpenRouter; Pre-Flight 2026-12-13: smoke serial **625 passed** (1 falha pré-existente do golden, provada por A/B no PR #106), Ruff `0` [356], Mypy `0` [190], secrets/wiring/structure/contracts PASS com a chave real presente)
- **Data de Descoberta**: 2026-12-13
- **Problema / Limitação Atual**: `CanonicalSecretScanner.scan_directory` ignorava diretórios ocultos, mas varria **arquivos** dotfile como `.env`: a chave OpenRouter (`sk-or-…`) casa o padrão `OpenAI API Key` e todo hook/audit local reprovava um workspace corretamente configurado (a `.env` é git-ignored e é o lugar sancionado das credenciais locais). O mesmo falso positivo derrubava o parecer determinístico do `security-reviewer` no swarm.
- **Solução Proposta**: `scan_directory` pula arquivos `.env`/`.env.*` locais, **exceto** os templates commitáveis (`.env.example`, `.env.sample`, `.env.template`), que continuam escaneáveis -- um segredo real colado neles segue detectado. `scan_file` explícito não muda (quem aponta para um `.env` específico quer escaneá-lo).
- **Benefícios Esperados**: workspace com credenciais locais (Coarena/OpenRouter/etc.) volta a passar nos gates sem enfraquecer a detecção no código versionado; o swarm volta a aprovar evidência limpa.
- **Componentes Afetados**: `src/corporate_engineer/quality/secret_scanner.py`, `tests/test_secret_scanner_dotenv_exclusion.py` (novo).
- **Complexidade**: Baixa (S).
- **Riscos**: um `.env` versionado por engano (fora do `.gitignore`) deixaria de ser varrido pelo scan de diretório -- mitigado por: templates continuarem escaneáveis, o scan explícito de arquivo continuar funcionando e o `.gitignore` do repo já cobrir `.env`.
- **Critérios de Aceite**: `.env`/`.env.local`/`.env.production` ignorados no scan de diretório; `.env.example` e arquivos comuns com segredo seguem detectados; scan explícito de `.env` detecta; suíte do scanner verde; pre-flight local verde com chave real presente no `.env`.

---

### 🔹 IMP-0082: Paridade com o Contrato de Hooks do Claude Code (`ADR-067`)
- **Categoria**: `AUTOMATION` | `SECURITY`
- **Status**: `VERIFIED` (MERGED [PR #110](https://github.com/jonatanciamarro/corporate-engineer/pull/110)..[PR #115](https://github.com/jonatanciamarro/corporate-engineer/pull/115) / `79adbe4`..`5b3ed32`; branch `feat/IMP-0082-claude-hooks-parity-onda1`; Ref: `ADR-067`, [PR-CORP-085](docs/pull_requests/PR-CORP-085.md), análise [ANALYSIS-CLAUDE-HOOKS-PARITY](docs/plans/ANALYSIS-CLAUDE-HOOKS-PARITY.md); evidência 2026-12-14: `tests/test_claude_hook_parity.py` 9 RED→GREEN, adapters 31 passed, comando do settings provado via bash real `rc=0`; Fase 0 na ordem com contratos PASS e Gate 1 aprovado; Pre-Flight 2026-12-14: smoke serial **647 passed** [1 falha pré-existente do golden, provada por A/B no PR #106], Ruff `0` [363], Mypy `0` [192], wiring/structure/contracts PASS. Onda 2 (branch `feat/IMP-0082-claude-hooks-parity-onda2`, [PR-CORP-086](docs/pull_requests/PR-CORP-086.md)): campos de entrada repassados, `PermissionRequest` e `PostToolUseFailure` mapeados, `PreToolUse` com `ask`/`additionalContext`; `tests/test_claude_hook_parity_wave2.py` 10 RED→GREEN (41 no conjunto dos adapters). Onda 3 (branch `feat/IMP-0082-claude-hooks-parity-onda3`, [PR-CORP-087](docs/pull_requests/PR-CORP-087.md)): `async` nos hooks pós-execução e `terminalSequence` no `Notification` (local, sem dispatch); `tests/test_claude_hook_parity_wave3.py` 5 RED→GREEN (46 no conjunto das três ondas + adapters); follow-ups restantes registrados no `ADR-067 §5`)

---

### 🔹 IMP-0083: Golden de Caracterização do Pipeline Hermético ao Ambiente
- **Categoria**: `QUALITY` | `RELIABILITY`
- **Status**: `VERIFIED` (MERGED [PR #116](https://github.com/jonatanciamarro/corporate-engineer/pull/116) / `fdba300`; branch `fix/IMP-0083-hermetic-pipeline-golden`; Ref: [PR-CORP-091](docs/pull_requests/PR-CORP-091.md); contexto `ADR-062 §9` / [PR-CORP-080 §5.5](docs/pull_requests/PR-CORP-080.md); evidência 2026-12-14: A/B `4 passed` com e sem `models/model_int8.onnx`)
- **Data de Descoberta**: 2026-12-14
- **Problema / Limitação Atual**: `test_golden_dry_run_pipeline_snapshot` alternava entre `test_sysinit_happy_path` (ONNX presente) e `test_skills_happy_path` (heurística) conforme o artefato gitignored existisse no workspace -- falhava localmente e passava no CI. Ocasionalmente já registrado no PR-CORP-080 §5.5 como "provável resíduo de máquina", mas a causa real é a detecção semântica de domínio do `ProactiveAnticipator` (ONNX vs heurística).
- **Solução Proposta**: `_force_heuristic_router(monkeypatch)` no teste fixa `anticipator.SystemOneRouter` no `HeuristicDecisionEngine` determinístico; golden commitado inalterado (heurística é o valor persistido).
- **Benefícios Esperados**: primeira execução de smoke 100% verde no workspace; o golden deixa de depender de artefato local e vale igual em CI/local.
- **Componentes Afetados**: `tests/test_graph_decomposition.py` (apenas o teste).
- **Complexidade**: Baixa (S).
- **Riscos**: mínimo (monkeypatch restrito ao teste; nenhum código de produção alterado).
- **Critérios de Aceite**: passa com e sem o artefato; nenhum outro teste afetado; pre-flight verde.

---

### 🔹 IMP-0084: Contrato `state-branch` Aceita Drift Pós-Merge
- **Categoria**: `GOVERNANCE` | `RELIABILITY`
- **Status**: `VERIFIED` (MERGED [PR #117](https://github.com/jonatanciamarro/corporate-engineer/pull/117) / `b467ddf`; branch `fix/IMP-0084-state-branch-merged-drift`; Ref: [PR-CORP-092](docs/pull_requests/PR-CORP-092.md); evidência 2026-12-14: 2 testes RED→GREEN em `tests/test_contract_enforcer_auto_pipeline.py`, arquivo 18/18)
- **Data de Descoberta**: 2026-12-14
- **Problema / Limitação Atual**: após cada merge, a `main` carrega um `state.md` que lista a branch recém-mergeada; o contrato `state-branch` comparava estritamente com o HEAD e passava a acusar drift em todo hook/audit subsequente, mesmo sem divergência real de trabalho.
- **Solução Proposta**: checagem inline em `_check_state_sync` -- só reprova quando a branch registrada difere do HEAD **e não é ancestral** dele (`git merge-base --is-ancestor`); branch desconhecida ou não mergeada continua `BLOCK`.
- **Benefícios Esperados**: fim do falso bloqueio pós-merge sem afrouxar a disciplina para divergência real.
- **Componentes Afetados**: `src/corporate_engineer/quality/contract_enforcer.py`, `tests/test_contract_enforcer_auto_pipeline.py`.
- **Complexidade**: Baixa (S).
- **Riscos**: mínimo (repo sem git ou branch inexistente caem no comportamento anterior de bloquear).
- **Critérios de Aceite**: drift mergeado não bloqueia; drift não mergeado bloqueia; suíte de contratos verde; pre-flight completo.

---

### 🔹 IMP-0085: Teste CHAOS do Launcher Hermético ao `PATH`
- **Categoria**: `QUALITY` | `RELIABILITY`
- **Status**: `VERIFIED` (MERGED [PR #122](https://github.com/jonatanciamarro/corporate-engineer/pull/122) / `c04f6df`; branch `fix/IMP-0085-path-hermetic-launcher-chaos`; Ref: [PR-CORP-093](docs/pull_requests/PR-CORP-093.md); evidência 2026-12-22: RED já observado no pre-push de 2026-12-21 (`spawnSync python ENOENT`); GREEN A/B no mesmo teste -- `1 passed` com e sem `.venv\Scripts` no PATH ambiente, arquivo 8/8, smoke **675 passed**, Ruff 0, Mypy 0)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: `tests/test_fallback_telemetry_and_onnx_default.py::test_mcp_wrapper_launch_mcp_mjs_and_hooks_json_prioritize_venv` copia o `launch_mcp.mjs` para um diretório temporário sem `.venv`, cai no fallback `python` do `PATH` e falha com `spawnSync python ENOENT` onde `python` não está no `PATH` (caso deste sandbox Windows). O pre-push strict audit reprova por fator de ambiente, não por regressão de código -- evidência 2026-12-21/22: o push só passou com `.venv\Scripts` injetado no `PATH`; o teste isolado passa (`1 passed`) com o `PATH` corrigido.
- **Solução Proposta**: tornar o subprocesso hermético -- injetar um `PATH` controlado (venv do projeto ou stub de `python` no diretório temporário) via `env=` no `subprocess.run`, como o `IMP-0083` fez com o golden do pipeline; opcionalmente skip estruturado quando o interpretador de fallback não existir.
- **Benefícios Esperados**: pre-push determinístico em qualquer máquina, fim da flake dependente de `PATH`, sem afrouxar a cobertura do launcher.
- **Componentes Afetados**: `tests/test_fallback_telemetry_and_onnx_default.py`.
- **Complexidade**: Baixa (S).
- **Riscos**: mínimo (o CHAOS continua exercitando o fallback; apenas o ambiente do subprocesso fica controlado).
- **Critérios de Aceite**: teste passa com e sem `python` no `PATH` (A/B como no `IMP-0083`); pre-push strict audit verde sem workaround de `PATH`; suíte smoke verde.

---

### 🔹 IMP-0086: Audit com Motivo da Falha de Testes
- **Categoria**: `QUALITY` | `DEVELOPER_EXPERIENCE`
- **Status**: `VERIFIED` (MERGED [PR #126](https://github.com/jonatanciamarro/corporate-engineer/pull/126); branch `feat/IMP-0086-sprint2-harness-reliability`; Ref: [PR-CORP-095](docs/pull_requests/PR-CORP-095.md); evidência 2026-12-22: `_test_failure_excerpt` imprime os nodeids `FAILED`/`ERROR` (ou último trecho) no modo texto; teste em `tests/test_sprint2_harness_reliability.py`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: `audit --strict` imprime só `❌ Strict Test Verification FAIL.` (`cli/commands/quality.py:331`), descartando o `stdout`/`stderr` que `QualityGateRunner.run_tests` já retorna (`quality/gate.py:148-154`). Em 2026-12-21, diagnosticar o pre-push reprovado exigiu reexecutar a suíte manualmente.
- **Solução Proposta**: no modo texto, imprimir o resumo do pytest (`short test summary info`, truncado) ou gravar o output completo em log e apontar o caminho; `--format json` mantém o payload integral.
- **Benefícios Esperados**: diagnóstico direto da falha, menos reexecuções de 100–600 s.
- **Componentes Afetados**: `src/corporate_engineer/cli/commands/quality.py`, `tests/`.
- **Complexidade**: Baixa-Média (S-M).
- **Riscos**: output gigante no terminal → truncar.
- **Critérios de Aceite**: falha de teste no audit imprime os nodeids que falharam (ou caminho do log); teste unitário cobre; smoke verde.

---

### 🔹 IMP-0087: Workers do Pre-Push Configuráveis por Ambiente
- **Categoria**: `AUTOMATION` | `RELIABILITY`
- **Status**: `VERIFIED` (MERGED [PR #126](https://github.com/jonatanciamarro/corporate-engineer/pull/126); branch `feat/IMP-0086-sprint2-harness-reliability`; Ref: [PR-CORP-095](docs/pull_requests/PR-CORP-095.md); evidência 2026-12-22: template do pre-push usa `--workers "${CORP_PREPUSH_WORKERS:-auto}"`; teste em `tests/test_sprint2_harness_reliability.py`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: `quality/git_hooks_installer.py:100` fixa `--workers auto` no hook gerado. No sandbox de 8 GB / 12 CPUs, `-n auto` derrubou o servidor por pressão de memória em 2026-12-21/22; o workaround (`--workers 2`) é sobrescrito sempre que o instalador regenera o hook.
- **Solução Proposta**: gerar `--workers "${CORP_PREPUSH_WORKERS:-auto}"` (ou ler config do workspace) e documentar em `AGENTS.md`.
- **Benefícios Esperados**: funciona em máquinas com pouca RAM sem editar hook.
- **Componentes Afetados**: `quality/git_hooks_installer.py`, `tests/`, docs.
- **Complexidade**: Baixa (S).
- **Riscos**: valor inválido → validar/ignorar no audit.
- **Critérios de Aceite**: hook gerado respeita a variável; default `auto` preservado; teste cobre.

---

### 🔹 IMP-0088: Auditoria de Drift de Registro do Backlog
- **Categoria**: `GOVERNANCE`
- **Status**: `VERIFIED` (MERGED [PR #128](https://github.com/jonatanciamarro/corporate-engineer/pull/128); branch `feat/IMP-0088-sprint4-governance-eval`; Ref: [PR-CORP-097](docs/pull_requests/PR-CORP-097.md); evidência 2026-12-22: contrato `registry-truth` sinaliza `backlog-drift` (WARN) para item `IMPLEMENTED` com branch já mergeada, usando `git merge-base --is-ancestor`; WARN visível no modo texto; 3 testes em `tests/test_sprint4_governance_eval.py`; os 12 itens dos Sprints 1–3 promovidos a `VERIFIED`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: em 2026-12-22, 7 itens estavam `IMPLEMENTED` no backlog mesmo com branches mergeadas; descoberto manualmente. O `contract_enforcer.py` já lê o backlog (linha 319) mas não valida status contra merges.
- **Solução Proposta**: contrato em `audit --contracts` que sinaliza item `IMPLEMENTED` cuja branch registrada já é ancestral de `main` (sugerindo promoção a `VERIFIED`), com a mesma checagem inline `git merge-base --is-ancestor` do `IMP-0084`.
- **Benefícios Esperados**: registro sempre fiel ao git.
- **Componentes Afetados**: `quality/contract_enforcer.py`, `tests/test_contract_enforcer_auto_pipeline.py`.
- **Complexidade**: Baixa-Média (S-M).
- **Riscos**: parsing do markdown frágil → tolerar formatos ausentes.
- **Critérios de Aceite**: mergeado sinaliza; não mergeado não; zero falso positivo no repo real; testes RED→GREEN.

---

### 🔹 IMP-0089: Ignorar Logs de Sessão no Git
- **Categoria**: `MAINTAINABILITY`
- **Status**: `VERIFIED` (MERGED [PR #125](https://github.com/jonatanciamarro/corporate-engineer/pull/125); branch `feat/IMP-0089-sprint1-registry-session-signal`; Ref: [PR-CORP-094](docs/pull_requests/PR-CORP-094.md); evidência 2026-12-22: regra `/*.log` no `.gitignore`, os logs de sessão saem do `git status`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: 11 `*.log` de sessões acumulados na raiz sem regra no `.gitignore`, poluindo o `git status`.
- **Solução Proposta**: regra `/*.log` (raiz) no `.gitignore`.
- **Benefícios Esperados**: workspace limpo.
- **Componentes Afetados**: `.gitignore`.
- **Complexidade**: Baixa (S).
- **Riscos**: nenhum (logs nunca versionados).
- **Critérios de Aceite**: logs somem do `git status`; nenhum arquivo versionado afetado.

---

### 🔹 IMP-0090: Hermeticidade Sistemática dos Testes de Subprocesso
- **Categoria**: `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #129](https://github.com/jonatanciamarro/corporate-engineer/pull/129); branch `feat/IMP-0090-sprint5-ai-integration-docs`; Ref: [PR-CORP-098](docs/pull_requests/PR-CORP-098.md); evidência 2026-12-22: `tests/test_subprocess_hermeticity.py` trava mecanicamente subprocessos de binário nu sem `env=` com allowlist justificada (git); auditoria encontrou 10 chamadas, todas git)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: testes que disparam subprocessos herdando o ambiente podem flakear por `PATH`/recursos da máquina (caso real do `IMP-0085`; no mesmo arquivo, os `subprocess.run` das linhas 260/372/400 ainda herdam o ambiente).
- **Solução Proposta**: varredura dos `subprocess.run`/`Popen` em `tests/` sem `env=`; injetar ambiente controlado onde o binário externo é o objeto; `skipif` explícito quando a ferramenta externa não existir.
- **Benefícios Esperados**: pre-push determinístico entre máquinas.
- **Componentes Afetados**: `tests/`.
- **Complexidade**: Média (M).
- **Riscos**: excesso de isolamento esconder bugs reais → manter o binário real.
- **Critérios de Aceite**: lista auditada documentada; testes passam com `PATH` mínimo; smoke verde.

---

### 🔹 IMP-0091: CI Não Roda o Tier Slow Duas Vezes
- **Categoria**: `EFFICIENCY` | `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #127](https://github.com/jonatanciamarro/corporate-engineer/pull/127); branch `feat/IMP-0091-sprint3-ci-coverage`; Ref: [PR-CORP-096](docs/pull_requests/PR-CORP-096.md); evidência 2026-12-22: job rápido com `-m "not slow"`, slow-tier mantém `-m slow`; teste em `tests/test_sprint3_ci_coverage.py`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: o job rápido roda `pytest tests/ -n auto` sem `-m "not slow"` (`.github/workflows/ci.yml:44`) e o job `slow-tier` roda `-m slow` de novo (`ci.yml:68`) — ~223 testes duplicados por PR.
- **Solução Proposta**: adicionar `-m "not slow"` ao job rápido.
- **Benefícios Esperados**: CI mais rápido/barato, sem perda de cobertura.
- **Componentes Afetados**: `.github/workflows/ci.yml`.
- **Complexidade**: Baixa (S).
- **Riscos**: nenhum (o slow continua coberto no job espelho).
- **Critérios de Aceite**: os dois jobs somam a suíte completa sem sobreposição.

---

### 🔹 IMP-0092: Gate de Cobertura Mínima
- **Categoria**: `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #127](https://github.com/jonatanciamarro/corporate-engineer/pull/127); branch `feat/IMP-0091-sprint3-ci-coverage`; Ref: [PR-CORP-096](docs/pull_requests/PR-CORP-096.md); evidência 2026-12-22: baseline medido **87%** na suíte completa (904 passed) → `[tool.coverage.report] fail_under = 85`; gate no CI combina os tiers)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: `pytest-cov` instalado, mas sem `--cov-fail-under` nem config de coverage; o baseline medido foi 87% (2026-12-08) e pode cair sem aviso.
- **Solução Proposta**: configurar `[tool.coverage]` + `--cov-fail-under` (ex.: 85) no CI e, opcionalmente, no `audit --strict`.
- **Benefícios Esperados**: regressão de cobertura vira falha explícita.
- **Componentes Afetados**: `pyproject.toml`, `.github/workflows/ci.yml`.
- **Complexidade**: Baixa (S).
- **Riscos**: piso alto demais travar PRs → começar no baseline com folga.
- **Critérios de Aceite**: CI falha abaixo do piso; piso documentado.

---

### 🔹 IMP-0093: `state.md` com Dashboard Compacto e Métricas Mais-Recentes-Primeiro
- **Categoria**: `MAINTAINABILITY`
- **Status**: `VERIFIED` (MERGED [PR #125](https://github.com/jonatanciamarro/corporate-engineer/pull/125); branch `feat/IMP-0089-sprint1-registry-session-signal`; Ref: [PR-CORP-094](docs/pull_requests/PR-CORP-094.md); evidência 2026-12-22: linha de Testes compactada com o resultado mais recente primeiro e histórico movido para a Seção 5 sem perda de conteúdo)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: a célula de Testes da Seção 1 tem 1000+ palavras e começa com `538/538 ... (2026-12-10)`; o `session_start.py:109` exibe esse prefixo como snapshot (real em 2026-12-22: smoke 675 passed).
- **Solução Proposta**: encurtar a linha para o último resultado + link para a Seção 5; mover o histórico para a Seção 5/arquivo.
- **Benefícios Esperados**: snapshot de sessão correto; leitura humana do estado.
- **Componentes Afetados**: `state.md`.
- **Complexidade**: Baixa-Média (S-M).
- **Riscos**: perder histórico → mover, não apagar.
- **Critérios de Aceite**: snapshot mostra o resultado mais recente; histórico preservado na Seção 5.

---

### 🔹 IMP-0094: Reconciliação da Tabela Resumo do Backlog
- **Categoria**: `GOVERNANCE`
- **Status**: `VERIFIED` (MERGED [PR #125](https://github.com/jonatanciamarro/corporate-engineer/pull/125); branch `feat/IMP-0089-sprint1-registry-session-signal`; Ref: [PR-CORP-094](docs/pull_requests/PR-CORP-094.md); evidência 2026-12-22: tabela resumo aposentada com nota de fonte única nas seções detalhadas, eliminando o drift tabela × seções)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: a tabela resumo para no `IMP-0054` (linha 81) enquanto as seções detalhadas vão até o `IMP-0085` (~linha 1290).
- **Solução Proposta**: completar as linhas faltantes ou aposentar a tabela em favor das seções (decidir no item).
- **Benefícios Esperados**: registro sem item faltante nem duplicação de fonte de verdade.
- **Componentes Afetados**: `.agents/orchestration/improvement-backlog.md`.
- **Complexidade**: Baixa (S).
- **Riscos**: duplicação de fonte de verdade → preferir aposentar a tabela.
- **Critérios de Aceite**: registro sem item faltante.

---

### 🔹 IMP-0095: Calibração do NLI (Platt/Isotônica) e Decisão de Threshold
- **Categoria**: `QUALITY` | `AI`
- **Status**: `VERIFIED` (MERGED [PR #128](https://github.com/jonatanciamarro/corporate-engineer/pull/128); branch `feat/IMP-0088-sprint4-governance-eval`; Ref: [PR-CORP-097](docs/pull_requests/PR-CORP-097.md); evidência 2026-12-22: `system_one/calibration.py` com Platt + isotônica (PAVA) + ECE/Brier e DTO `CalibrationReport`; CLI `dataset calibration --input`; 2 testes. Decisão de threshold sobre a semântica viva continua pendente de aprovação do resultado)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: accuracy alta com ECE 0.596 no holdout (`IMP-0056`/`ADR-062`); a calibração foi adiada por exigir aprovação.
- **Solução Proposta**: ajustar o calibrador no split de validação, avaliar no holdout selado e decidir o threshold com o scorecard; mudança da semântica viva só após aprovação do resultado.
- **Benefícios Esperados**: probabilidades confiáveis para decisões e gates.
- **Componentes Afetados**: `system_one/`, `eval/`, `models/`.
- **Complexidade**: Média (M).
- **Riscos**: overfit no holdout → calibrar só na validação.
- **Critérios de Aceite**: ECE reduzido sem perder accuracy; decisão registrada em ADR.

---

### 🔹 IMP-0096: Check Automático de Drift do Eval vs `ADR-062 §8`
- **Categoria**: `GOVERNANCE`
- **Status**: `VERIFIED` (MERGED [PR #128](https://github.com/jonatanciamarro/corporate-engineer/pull/128); branch `feat/IMP-0088-sprint4-governance-eval`; Ref: [PR-CORP-097](docs/pull_requests/PR-CORP-097.md); evidência 2026-12-22: `parse_adr_baseline_accuracy` + `latest_eval_report` + `check_eval_drift` em `eval/holdout.py`, CLI `eval-drift` (tolerância 2 pp) e refiner mapeado; 2 testes)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: o drift dos números do holdout foi registrado à mão em `ADR-062 §9`.
- **Solução Proposta**: comparar a tabela do ADR com o último relatório persistido em `data/evals/` e alertar quando divergir.
- **Benefícios Esperados**: números documentados sempre conferem com a execução real.
- **Componentes Afetados**: `eval/`, `cli/commands/evaluation.py`, testes.
- **Complexidade**: Baixa (S).
- **Riscos**: relatórios ausentes → skip estruturado.
- **Critérios de Aceite**: divergência detectada com mensagem; sem relatório não falha.

---

### 🔹 IMP-0097: Backoff/Cache Consciente de Quota no Swarm LLM (429)
- **Categoria**: `RELIABILITY`
- **Status**: `VERIFIED` (MERGED [PR #129](https://github.com/jonatanciamarro/corporate-engineer/pull/129); branch `feat/IMP-0090-sprint5-ai-integration-docs`; Ref: [PR-CORP-098](docs/pull_requests/PR-CORP-098.md); evidência 2026-12-22: `_generate_text_with_quota_backoff` com cache TTL de 60 s (chave modelo+transporte+prompt) e backoff exponencial só em `http-429`; 2 testes com transporte fake e relógio injetado)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: sondas de 2026-12-13 com 429 de quota free compartilhada; sem retry/cache, cada tentativa gasta quota e degrada o fluxo.
- **Solução Proposta**: respeitar `Retry-After`, backoff limitado, cache de resposta por (model, prompt) com TTL curto e marcador de degradação explícito.
- **Benefícios Esperados**: uso diário previsível do plano free.
- **Componentes Afetados**: `orchestrator/swarm_llm.py`, testes.
- **Complexidade**: Média (M).
- **Riscos**: cache mascarar resposta velha → TTL curto.
- **Critérios de Aceite**: 429 não derruba a tarefa; fallback rotulado preservado; testes com transporte fake.

---

### 🔹 IMP-0098: Smoke ao Vivo do Swarm com Skip Sem Chave + Fixture
- **Categoria**: `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #128](https://github.com/jonatanciamarro/corporate-engineer/pull/128); branch `feat/IMP-0088-sprint4-governance-eval`; Ref: [PR-CORP-097](docs/pull_requests/PR-CORP-097.md); evidência 2026-12-22: fixture sanitizada `tests/fixtures/openrouter_chat_completion.json` replayada offline + smoke ao vivo marcado `slow` com skip duplo (`CORP_SWARM_LIVE_SMOKE!=1` ou sem chave); 2 testes)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: o smoke ao vivo do OpenRouter ficou pendente de chave no `.env` (`IMP-0079 §5`).
- **Solução Proposta**: teste que pula sem chave e, quando houver, grava fixture sanitizada para regressão offline.
- **Benefícios Esperados**: fecha o buraco do transporte vivo sem custo em CI.
- **Componentes Afetados**: `tests/`, `data/`.
- **Complexidade**: Baixa-Média (S-M).
- **Riscos**: fixture conter conteúdo sensível → sanitizar.
- **Critérios de Aceite**: skip limpo sem chave; fixture sanitizada versionada.

---

### 🔹 IMP-0099: Mutation Testing Agendado (Nightly)
- **Categoria**: `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #127](https://github.com/jonatanciamarro/corporate-engineer/pull/127); branch `feat/IMP-0091-sprint3-ci-coverage`; Ref: [PR-CORP-096](docs/pull_requests/PR-CORP-096.md); evidência 2026-12-22: `.github/workflows/mutation-nightly.yml` com `schedule` + `workflow_dispatch`, `--max-mutants 30`, resumo do score e artifact do relatório)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: `--mutation` existe mas nada o executa periodicamente.
- **Solução Proposta**: job noturno (ou workflow manual) nos módulos alterados recentemente, com relatório publicado.
- **Benefícios Esperados**: pega testes fracos que o smoke não pega.
- **Componentes Afetados**: `.github/workflows/`, `quality/mutation.py`.
- **Complexidade**: Média (M).
- **Riscos**: custo de CI → limitar a arquivos alterados e `--max-mutants`.
- **Critérios de Aceite**: relatório gerado; mutantes sobreviventes listados.

---

### 🔹 IMP-0100: Descoberta de Interpretador no `launch_mcp.mjs` em Paridade com o `doctor`
- **Categoria**: `RELIABILITY`
- **Status**: `VERIFIED` (MERGED [PR #126](https://github.com/jonatanciamarro/corporate-engineer/pull/126); branch `feat/IMP-0086-sprint2-harness-reliability`; Ref: [PR-CORP-095](docs/pull_requests/PR-CORP-095.md); evidência 2026-12-22: `launch_mcp.mjs` resolve `CORP_PYTHON_BIN` e locais conhecidos (uv/Python local) via glob mínimo; teste CHAOS com `PATH` vazio passa)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: o launcher tenta `.venv` e depois `python` nu; quando a `.venv` some (3× nesta semana), o MCP não sobe se não houver `python` no `PATH`.
- **Solução Proposta**: reaproveitar a cadeia de descoberta do `doctor` (uv, py launcher, locais conhecidos) no `launch_mcp.mjs`.
- **Benefícios Esperados**: MCP sobe mesmo com ambiente degradado.
- **Componentes Afetados**: `.agents/plugins/corporate-engineer/launch_mcp.mjs`, `tests/`.
- **Complexidade**: Baixa-Média (S-M).
- **Riscos**: ordem de precedência → manter `.venv` primeiro.
- **Critérios de Aceite**: sem `.venv` e sem `python` no `PATH` o MCP sobe via descoberta alternativa; fallback JSON preservado.

---

### 🔹 IMP-0101: Mensagem de Bloqueio do `pre_tool_security_guard` com Remediação Exata
- **Categoria**: `AUTOMATION` | `UX`
- **Status**: `VERIFIED` (MERGED [PR #126](https://github.com/jonatanciamarro/corporate-engineer/pull/126); branch `feat/IMP-0086-sprint2-harness-reliability`; Ref: [PR-CORP-095](docs/pull_requests/PR-CORP-095.md); evidência 2026-12-22: `_internal_error_reason` anexa `uv python install 3.11.9` + `uv pip install -e ".[dev,onnx]"` ao deny fail-closed; teste em `tests/test_sprint2_harness_reliability.py`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: com a `.venv` quebrada, o guard fail-closed bloqueia `shell`/`write`/`edit` com texto genérico; a recuperação foi manual 3× nesta semana.
- **Solução Proposta**: incluir no bloqueio o comando exato de remediação (`uv python install 3.11.9` + `uv pip install -e ".[dev,onnx]"`).
- **Benefícios Esperados**: recuperação em um passo.
- **Componentes Afetados**: hook `pre_tool_security_guard`, testes de hooks.
- **Complexidade**: Baixa (S).
- **Riscos**: mensagem longa → truncar.
- **Critérios de Aceite**: bloqueio traz o comando; teste cobre.

---

### 🔹 IMP-0102: Restantes do `ADR-067 §5` (Plugin, HTTP, Locais Extras)
- **Categoria**: `INTEGRATION`
- **Status**: `VERIFIED` (branch `feat/IMP-0090-sprint5-ai-integration-docs`; Ref: [PR-CORP-098](docs/pull_requests/PR-CORP-098.md); evidência 2026-12-22: decisão registrada por item no `ADR-067 §5` -- `http`/plugin/locais extras sem consumidor real, mantidos fora com justificativa; `.claude/settings.local.json` git-ignored)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: follow-ups deliberadamente fora de escopo: empacotamento dos hooks em plugin, handler `http` e locais de config extras.
- **Solução Proposta**: avaliar cada um com o custo/benefício do `ADR-067 §5` e implementar os aprovados.
- **Benefícios Esperados**: paridade completa com o contrato de hooks do Claude Code.
- **Componentes Afetados**: `.claude/settings.json`, `.codex/hooks.json`, `harness_hook.py`, plugin OpenCode.
- **Complexidade**: Média-Alta (M-L).
- **Riscos**: orçamento de 1,5 s do harness.
- **Critérios de Aceite**: decisão registrada por item; paridade `hooks.json`×plugin preservada.

---

### 🔹 IMP-0103: Classificar Drift de Branch como "Mergeado" no Resumo de Sessão
- **Categoria**: `GOVERNANCE`
- **Status**: `VERIFIED` (MERGED [PR #125](https://github.com/jonatanciamarro/corporate-engineer/pull/125); branch `feat/IMP-0089-sprint1-registry-session-signal`; Ref: [PR-CORP-094](docs/pull_requests/PR-CORP-094.md); evidência 2026-12-22: `session_start.py` classifica drift já mergeado como `merged` via `git merge-base --is-ancestor` (falha de git mantém `drift`); 2 testes novos em `tests/test_runtime_honesty_and_wiring.py`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: o resumo exibe `State.md lists: docs/turnover-118 (drift)` para branch já mergeada; o `IMP-0084` já aceita esse caso no contrato.
- **Solução Proposta**: na exibição, classificar com `git merge-base --is-ancestor`: "merged" vs "drift".
- **Benefícios Esperados**: fim do alarme falso no início de cada sessão.
- **Componentes Afetados**: componente que gera o resumo (hook/plugin), testes.
- **Complexidade**: Baixa (S).
- **Riscos**: nenhum.
- **Critérios de Aceite**: branch mergeada aparece como merged; não mergeada continua drift.

---

### 🔹 IMP-0104: Cobertura Combinada Fast+Slow
- **Categoria**: `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #127](https://github.com/jonatanciamarro/corporate-engineer/pull/127); branch `feat/IMP-0091-sprint3-ci-coverage`; Ref: [PR-CORP-096](docs/pull_requests/PR-CORP-096.md); evidência 2026-12-22: jobs publicam `.coverage.fast`/`.coverage.slow` (artifacts) e o job `coverage-gate` roda `coverage combine` + `coverage report` com o piso do `pyproject.toml`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: os tiers rodam em jobs separados no CI; nenhum agrega a cobertura dos dois.
- **Solução Proposta**: publicar `coverage.xml` por job e combinar (artifact + `coverage combine`).
- **Benefícios Esperados**: visão real da cobertura no CI.
- **Componentes Afetados**: `.github/workflows/ci.yml`.
- **Complexidade**: Média (M).
- **Riscos**: combinação frágil → validar no próprio PR.
- **Critérios de Aceite**: relatório combinado disponível no CI.

---

### 🔹 IMP-0105: `RUNBOOK` Operacional a Partir da Seção 7 da Análise E2E
- **Categoria**: `DOCUMENTATION`
- **Status**: `VERIFIED` (MERGED [PR #129](https://github.com/jonatanciamarro/corporate-engineer/pull/129); branch `feat/IMP-0090-sprint5-ai-integration-docs`; Ref: [PR-CORP-098](docs/pull_requests/PR-CORP-098.md); evidência 2026-12-22: `docs/RUNBOOK.md` com 7 seções acionáveis ancoradas em casos reais do repo)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: a análise E2E propôs o lado humano & operacional, mas não há runbook acionável.
- **Solução Proposta**: `docs/RUNBOOK.md` com ambiente quebrado, ticket ruim, review político, on-call/incidente e legado.
- **Benefícios Esperados**: operação previsível em situações reais.
- **Componentes Afetados**: `docs/`.
- **Complexidade**: Média (M).
- **Riscos**: virar texto decorativo → cada seção com passos acionáveis.
- **Critérios de Aceite**: runbook revisado com casos reais do repo.
- **Data de Descoberta**: 2026-12-14
- **Problema / Limitação Atual**: os hooks dos harnesses usavam `python` nu (inexistente no PATH deste sandbox), não fechavam em timeout/crash do guard (`PreToolUse` do Claude segue em falha não-bloqueante), não cobriam `NotebookEdit`/tools MCP e tinham timeouts invertidos; `stop_hook_active` era descartado pelo adapter.
- **Solução Proposta (Onda 1)**: `${CLAUDE_PROJECT_DIR}` + cadeia da `.venv` nos lançadores, `onFailure: block`, matcher `NotebookEdit|mcp__.*`, ordering 60 > 45 > 30 s, `stop_hook_active` repassado, Stop com `additionalContext` e `NotebookEdit` normalizado.
- **Benefícios Esperados**: o guard passa a rodar de fato e a fechar em falha; sem bypass por tools MCP/notebooks; Stop sem loop de bloqueio.
- **Componentes Afetados**: `.claude/settings.json`, `.codex/hooks.json`, `harness_hook.py`, `tests/test_claude_hook_parity.py`, governança.
- **Complexidade**: Média (M) na Onda 1; Ondas 2/3 maiores (`ADR-067 §5`).
- **Riscos**: matcher mais amplo custa mais por tool MCP; `onFailure: block` exige hook saudável; `stop_hook_active` mal tratado removeria a proteção do Stop.
- **Critérios de Aceite**: Onda 1 verde em TDD + pre-flight; configuração declarativa sem `python` nu; hooks vivos `5/5 rc=0`; plugin OpenCode e `hooks.json`×plugin paridade preservadas.


---

### 🔹 IMP-0106: `state.md` -- Compactar a Célula "Ambiente Local"
- **Categoria**: `MAINTAINABILITY`
- **Status**: `VERIFIED` (MERGED [PR #132](https://github.com/jonatanciamarro/corporate-engineer/pull/132); branch `feat/IMP-0106-sprint6-docs-registry`; Ref: [PR-CORP-099](docs/pull_requests/PR-CORP-099.md); evidência 2026-12-22: célula resumida ao estado atual e histórico (1.993 chars) movido para a Seção 5 sem perda)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: a célula "Ambiente Local" da Seção 1 acumula 1000+ palavras de histórico de recuperações; o `IMP-0093` resolveu o mesmo problema na linha de Testes.
- **Solução Proposta**: resumir a célula ao estado atual + ponteiro, movendo o histórico para a Seção 5 (sem perda).
- **Benefícios Esperados**: leitura humana e parse do `session_start` estáveis.
- **Componentes Afetados**: `state.md`.
- **Complexidade**: Baixa (S).
- **Riscos**: perder histórico → mover, não apagar.
- **Critérios de Aceite**: célula curta; histórico preservado na Seção 5.

---

### 🔹 IMP-0107: Documentar `CORP_PREPUSH_WORKERS` no `AGENTS.md`
- **Categoria**: `DOCUMENTATION`
- **Status**: `VERIFIED` (MERGED [PR #132](https://github.com/jonatanciamarro/corporate-engineer/pull/132); branch `feat/IMP-0106-sprint6-docs-registry`; Ref: [PR-CORP-099](docs/pull_requests/PR-CORP-099.md); evidência 2026-12-22: variável documentada nos Comandos do `AGENTS.md` com exemplo)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: o `IMP-0087` tornou os workers configuráveis, mas o `AGENTS.md` (guia operacional) não menciona a variável.
- **Solução Proposta**: adicionar `CORP_PREPUSH_WORKERS` (default `auto`) às notas de comandos/ambiente do `AGENTS.md`.
- **Benefícios Esperados**: workaround de memória documentado, sem edição manual do hook.
- **Componentes Afetados**: `AGENTS.md`.
- **Complexidade**: Baixa (S).
- **Riscos**: nenhum.
- **Critérios de Aceite**: variável documentada com exemplo (`CORP_PREPUSH_WORKERS=2`).

---

### 🔹 IMP-0108: Piso de Cobertura com Ratchet (85 → 87)
- **Categoria**: `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #133](https://github.com/jonatanciamarro/corporate-engineer/pull/133); branch `feat/IMP-0108-sprint7-quality-ci`; Ref: [PR-CORP-100](docs/pull_requests/PR-CORP-100.md); evidência 2026-12-22: `fail_under = 87` no `pyproject.toml` (baseline medido 87%) e regra de ratchet documentada no `RUNBOOK`; teste em `tests/test_sprint7_quality_ci.py`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: `fail_under = 85` com baseline medido de 87% (2026-12-22) deixa 2 pp de folga que permitem regressão silenciosa.
- **Solução Proposta**: subir o piso para 87 e documentar a regra de ratchet (só sobe, nunca desce) no `RUNBOOK`.
- **Benefícios Esperados**: regressões de cobertura capturadas imediatamente.
- **Componentes Afetados**: `pyproject.toml`, `docs/RUNBOOK.md`.
- **Complexidade**: Baixa (S).
- **Riscos**: flutuação de cobertura entre ambientes → o piso é medido no job combinado do CI.
- **Critérios de Aceite**: CI do PR verde com o novo piso; regra documentada.

---

### 🔹 IMP-0109: MCP Tools Read-Only `eval_drift` e `calibration_report`
- **Categoria**: `INTEGRATION`
- **Status**: `VERIFIED` (MERGED [PR #134](https://github.com/jonatanciamarro/corporate-engineer/pull/134); branch `feat/IMP-0109-sprint8-ai-mcp`; Ref: [PR-CORP-101](docs/pull_requests/PR-CORP-101.md); evidência 2026-12-22: tools `eval_drift` e `calibration_report` registradas read-only (`mutating=False`) no `TOOL_SPECS` + handlers; catálogo 25 → 27 com golden regenerado)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: `eval-drift` (`IMP-0096`) e a calibração (`IMP-0095`) só são alcançáveis pela CLI; o 6º elo (tool MCP) fica na allowlist em vez de vivo.
- **Solução Proposta**: adicionar tools read-only `eval_drift` e `calibration_report` ao `CorporateEngineerMCPServer` (catálogo 25 → 27, golden regenerado).
- **Benefícios Esperados**: agentes consultam drift e calibração no loop vivo.
- **Componentes Afetados**: `mcp/server.py`, `tests/golden/mcp_tool_catalog.json`, testes.
- **Complexidade**: Média (M).
- **Riscos**: `mcp/server.py` no baseline estrutural → extrair handlers auxiliares se preciso.
- **Critérios de Aceite**: tools listadas no handshake stdio, read-only, golden atualizado, wiring strict PASS.

---

### 🔹 IMP-0110: Tendência do Mutation Score (Nightly Persistida)
- **Categoria**: `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #133](https://github.com/jonatanciamarro/corporate-engineer/pull/133); branch `feat/IMP-0108-sprint7-quality-ci`; Ref: [PR-CORP-100](docs/pull_requests/PR-CORP-100.md); evidência 2026-12-22: `mutation-nightly.yml` com cache rolante `mutation-trend.jsonl` (restore/save) e alerta `::warning::` quando o score cai > 5 pp)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: o relatório noturno (`IMP-0099`) é efêmero -- sem histórico não se vê degradação do score.
- **Solução Proposta**: persistir o resumo por execução (artifact + linha no job summary) e comparar com o último valor, alertando se cair mais de 5 pp.
- **Benefícios Esperados**: visibilidade da qualidade da suíte ao longo do tempo.
- **Componentes Afetados**: `.github/workflows/mutation-nightly.yml`.
- **Complexidade**: Média (M).
- **Riscos**: sem storage persistente entre runs → artifact + cache ou commit manual; decidir no item.
- **Critérios de Aceite**: comparação publicada no log do workflow.

---

### 🔹 IMP-0111: `eval-holdout --dump-pairs` para a Calibração
- **Categoria**: `AI` | `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #134](https://github.com/jonatanciamarro/corporate-engineer/pull/134); branch `feat/IMP-0109-sprint8-ai-mcp`; Ref: [PR-CORP-101](docs/pull_requests/PR-CORP-101.md); evidência 2026-12-22: `--dump-pairs` coleta `ranking_pairs` por engine via `ranking_sink` e grava `{prefix}.{engine}.jsonl` consumível por `dataset calibration --input`; teste de roundtrip)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: a calibração (`IMP-0095`) lê pares `(prob, label)` de JSONL manual -- nada no pipeline gera esses pares do holdout real.
- **Solução Proposta**: flag `--dump-pairs <path>` no `eval-holdout` gravando os pares do engine avaliado (sanitizados) para alimentar `dataset calibration --input`.
- **Benefícios Esperados**: fecha o loop eval → calibração com dados reais.
- **Componentes Afetados**: `eval/holdout.py`, `cli/commands/evaluation.py`, testes.
- **Complexidade**: Média (M).
- **Riscos**: crescer `holdout.py` → extrair helper.
- **Critérios de Aceite**: pares gravados e consumíveis pelo calibrador; teste RED→GREEN.

---

### 🔹 IMP-0112: Linkar `RUNBOOK.md` no `AGENTS.md` e `README`
- **Categoria**: `DOCUMENTATION`
- **Status**: `VERIFIED` (MERGED [PR #132](https://github.com/jonatanciamarro/corporate-engineer/pull/132); branch `feat/IMP-0106-sprint6-docs-registry`; Ref: [PR-CORP-099](docs/pull_requests/PR-CORP-099.md); evidência 2026-12-22: links para `docs/RUNBOOK.md` nos Comandos do `AGENTS.md` e na seção 9 do `README.md`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: o runbook (`IMP-0105`) não é descoberto por quem chega ao repo.
- **Solução Proposta**: adicionar links para `docs/RUNBOOK.md` no `AGENTS.md` e no `README.md`.
- **Benefícios Esperados**: operação acessível no momento do incidente.
- **Componentes Afetados**: `AGENTS.md`, `README.md`.
- **Complexidade**: Baixa (S).
- **Riscos**: nenhum.
- **Critérios de Aceite**: links presentes e válidos.

---

### 🔹 IMP-0113: Workers do Pre-Push Conscientes da RAM Total
- **Categoria**: `RELIABILITY`
- **Status**: `VERIFIED` (MERGED [PR #133](https://github.com/jonatanciamarro/corporate-engineer/pull/133); branch `feat/IMP-0108-sprint7-quality-ci`; Ref: [PR-CORP-100](docs/pull_requests/PR-CORP-100.md); evidência 2026-12-22: `_total_ram_gb` (ctypes no Windows, sysconf no POSIX) + `_resolve_worker_count` capando `auto` a 4 workers com aviso em stderr quando RAM < 12 GB; teste com RAM simulada)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: `CORP_PREPUSH_WORKERS` é manual; máquinas com pouca RAM (8 GB) só descobrem o limite quando o processo é morto.
- **Solução Proposta**: no `audit`, quando `--workers auto` e a RAM total < 12 GB, reduzir o paralelismo (ex.: min(4, cpu)) com aviso em stderr.
- **Benefícios Esperados**: pre-push estável por padrão em máquinas pequenas.
- **Componentes Afetados**: `quality/gate.py`, `cli/commands/quality.py`, testes.
- **Complexidade**: Baixa-Média (S-M).
- **Riscos**: detecção de RAM varia por SO → best-effort com fallback para `auto`.
- **Critérios de Aceite**: teste com RAM simulada; pre-push continua verde.

---

### 🔹 IMP-0114: `state.md` -- Compactação Real e Ratchet de Tamanho
- **Categoria**: `MAINTAINABILITY`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-102](docs/pull_requests/PR-CORP-102.md); evidência 2026-12-22: state.md 154.947 -> 31.845 bytes (archive v2 sem perda) + contrato `state-size` (BLOCK > 45 KB))
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: o `state.md` tem 154.394 bytes e a própria Seção 2 promete "(Últimas 3 Ondas + Onda Ativa)", mas contém dezenas de ondas concluídas; o arquivo é lido no início de toda sessão e pelos hooks, com custo de contexto recorrente e parse frágil.
- **Solução Proposta**: mover as ondas concluídas para `docs/history/state_archive_v2.md` (sem perda), manter Seção 1 + onda ativa + últimas 3 e adicionar contrato/teto de tamanho no `ContractEnforcer` (ou teste) que falha acima do limite e orienta o turnover a arquivar.
- **Benefícios Esperados**: contexto inicial previsível, sem perda de histórico.
- **Componentes Afetados**: `state.md`, `docs/history/`, `quality/contract_enforcer.py`, testes.
- **Complexidade**: Média (M).
- **Riscos**: remover histórico em vez de movê-lo → regra explícita de mover, nunca apagar.
- **Critérios de Aceite**: `state.md` abaixo do teto acordado; conteúdo antigo preservado no arquivo; teste RED→GREEN do contrato.

---

### 🔹 IMP-0115: Índice Auto-Gerado de ADRs
- **Categoria**: `DOCUMENTATION` | `MAINTAINABILITY`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-102](docs/pull_requests/PR-CORP-102.md); evidência 2026-12-22: docs/adr/INDEX.md com 67 ADRs + `scripts/generate_adr_index.py --check`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: existem 67 arquivos `ADR-*.md` em `docs/adr/` e nenhum índice/README; descobrir a decisão vigente de um tema exige grep manual.
- **Solução Proposta**: gerar `docs/adr/INDEX.md` (ID, título, status/tema) a partir dos títulos e de um frontmatter mínimo (ou convenção de nome), com teste-guarda que reprova índice desatualizado.
- **Benefícios Esperados**: navegação imediata e trava mecânica contra drift.
- **Componentes Afetados**: `docs/adr/INDEX.md`, gerador em `scripts/` ou CLI, teste.
- **Complexidade**: Baixa (S).
- **Riscos**: índice vira teatro se não houver guarda → teste de regeneração.
- **Critérios de Aceite**: índice cobre 100% dos ADRs; teste falha se um ADR novo não for regenerado.

---

### 🔹 IMP-0116: Contrato de Documentação das Variáveis de Ambiente
- **Categoria**: `DOCUMENTATION` | `QUALITY`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-102](docs/pull_requests/PR-CORP-102.md); evidência 2026-12-22: 7 variáveis CORP_* documentadas no .env.example + contrato de drift no teste)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: o código lê 10+ variáveis (`CORP_GIT_TIMEOUT`, `CORP_MCP_STDIO_TIMEOUT`, `CORP_TEST_TIMEOUT`, `CORP_PREPUSH_WORKERS`, `CORP_DISABLE_ONNX_CACHE`, `CORP_STRUCTURAL_BUDGET`, `CORP_S1_CONFIDENCE_FLOOR`, `CORP_SWARM_*`, `CORP_OPENCODE_BIN`...), mas o `.env.example` documenta apenas as do swarm LLM.
- **Solução Proposta**: tabela única em `.env.example` (ou `docs/ENVIRONMENT.md`) + teste que varre `os.environ.get("CORP_...")`/constantes no `src/` e exige que toda variável esteja documentada (e vice-versa, sem entradas podres).
- **Benefícios Esperados**: operação previsível e fim dos knobs "secretos".
- **Componentes Afetados**: `.env.example`, teste novo.
- **Complexidade**: Baixa-Média (S-M).
- **Riscos**: variáveis dinâmicas/prefixadas → allowlist explícita.
- **Critérios de Aceite**: contrato verde no repo inteiro; entrada nova sem doc reprova.

---

### 🔹 IMP-0117: Job Windows no CI
- **Categoria**: `RELIABILITY` | `CI/CD`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-103](docs/pull_requests/PR-CORP-103.md); evidência 2026-12-22: job `windows-smoke` + `timeout-minutes` em todos os jobs + `concurrency` com cancelamento)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: todos os jobs do CI principal rodam em `ubuntu-latest`, mas o alvo operacional real é Windows (registro de DLLs, `taskkill /T /F`, resolução de `.venv\Scripts`, ctypes de RAM, launchers PowerShell); regressões de plataforma só aparecem na máquina do usuário.
- **Solução Proposta**: job `windows-smoke` (`windows-latest`, tier `not slow`, `-n auto`) + `timeout-minutes` e `concurrency` com cancelamento nos workflows.
- **Benefícios Esperados**: regressão Windows capturada no PR e menos runs obsoletos.
- **Componentes Afetados**: `.github/workflows/ci.yml`.
- **Complexidade**: Média (M).
- **Riscos**: runner Windows mais lento/caro → smoke tier e timeout curto.
- **Critérios de Aceite**: job Windows verde em PR de prova, com duração aceitável.

---

### 🔹 IMP-0118: `pip-audit` no CI + Dependabot
- **Categoria**: `SECURITY` | `CI/CD`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-103](docs/pull_requests/PR-CORP-103.md); evidência 2026-12-22: `pip-audit --skip-editable` no CI + `.github/dependabot.yml` (pip/Actions) + dev deps)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: não há varredura de vulnerabilidades em dependências nem `dependabot.yml`; o scanner de segredos cobre credenciais, não CVEs de pacotes, e Actions ficam presas em versões antigas.
- **Solução Proposta**: passo `pip-audit` no CI (com allowlist justificada para falso-positivo) e Dependabot semanal para `pip` e `github-actions`.
- **Benefícios Esperados**: CVEs e Actions desatualizadas visíveis e atualizáveis por PR.
- **Componentes Afetados**: `.github/workflows/ci.yml`, `.github/dependabot.yml`, `pyproject.toml` (extra `dev`).
- **Complexidade**: Baixa (S).
- **Riscos**: advisory sem fix disponível quebra o CI → allowlist com justificativa e data.
- **Critérios de Aceite**: CI executa `pip-audit`; Dependabot abre PR de teste.

---

### 🔹 IMP-0119: Detecção Noturna de Testes Flaky
- **Categoria**: `QUALITY` | `RELIABILITY`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-103](docs/pull_requests/PR-CORP-103.md); evidência 2026-12-22: `.github/workflows/flaky-nightly.yml` (smoke 2x com ordem aleatória; candidatos em artifact))
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: já houve flake real (teste de hook estourando timeout sob carga paralela); não há repetição, ordem aleatória nem quarentena, então flakes reaparecem como falha intermitente no pre-push.
- **Solução Proposta**: `pytest-randomly` (seed no log) + job noturno repetindo o tier smoke 2× e publicando como artifact a lista de testes intermitentes; nada bloqueia o CI principal.
- **Benefícios Esperados**: evidência para consertar/quarentenar em vez de rerodar às cegas.
- **Componentes Afetados**: `pyproject.toml`, workflow noturno, `tests/conftest.py`.
- **Complexidade**: Média (M).
- **Riscos**: ordem aleatória expõe dependências ocultas entre testes → ganho, não écart dividers.
- **Critérios de Aceite**: relatório noturno publicado com seed e testes instáveis.

---

### 🔹 IMP-0120: Guarda de Rede na Suíte (Hermeticidade Mecânica)
- **Categoria**: `RELIABILITY` | `QUALITY`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-104](docs/pull_requests/PR-CORP-104.md); evidência 2026-12-22: guarda de socket no conftest + marker `allow_network` (smoke ao vivo marcado))
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: o `IMP-0090` tornou os subprocessos herméticos ao binário nu, mas nada impede um teste de abrir socket real: não há fixture de rede no `conftest.py`.
- **Solução Proposta**: fixture autouse de sessão bloqueando `socket.connect`/`create_connection` fora de `localhost`/pipes, com marker `allow_network` para smoke ao vivo (já skip sem chave).
- **Benefícios Esperados**: fim do egress acidental e de testes dependentes de rede.
- **Componentes Afetados**: `tests/conftest.py`, marcador no `pyproject.toml`, allowlist pontual.
- **Complexidade**: Média (M).
- **Riscos**: falso bloqueio de clientes legítimos (MCP local) → allowlist de loopback.
- **Critérios de Aceite**: suíte verde com a guarda; teste de prova (conexão real) reprova sem o marker.

---

### 🔹 IMP-0121: Sonda `swarm_llm` no `/sysinit`
- **Categoria**: `INTEGRATION` | `OBSERVABILITY`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-104](docs/pull_requests/PR-CORP-104.md); evidência 2026-12-22: `probe_swarm_llm_readiness` (provider/modelo/timeout/chave booleana) como 7ª sonda do /sysinit)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: o `/sysinit` cobre estado/git, doctor, ONNX, handshake MCP, fast gate e adapters, mas não o executor LLM dos Gates: provedor, modelo, presença de chave (sem valor) e timeout só aparecem quando o Gate roda e degrada.
- **Solução Proposta**: 7ª sonda read-only reportando `provider`, `model_ref`, chave configurada (booleano), timeout e se está na sessão do harness; `WARN` quando incompleto, nunca `FAIL` (LLM é opcional).
- **Benefícios Esperados**: prontidão do swarm visível no wake-up.
- **Componentes Afetados**: `orchestrator/sysinit.py`, DTOs em `models/`, testes, `.agents/workflows/sysinit.md`.
- **Complexidade**: Baixa-Média (S-M).
- **Riscos**: sonda fazer chamada de rede no wake-up → apenas leitura de configuração.
- **Critérios de Aceite**: sonda no relatório (texto/JSON) e no MCP `sysinit_probe`; teste RED→GREEN.

---

### 🔹 IMP-0122: Holdout v3 Selado e Não Contaminado
- **Categoria**: `AI` | `QUALITY`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-104](docs/pull_requests/PR-CORP-104.md); evidência 2026-12-22: `test_v3.jsonl` + `split_v3_manifest.json` (35 respondíveis, disjunto de v1/v2) + janela `--since/--no-merges` + ADR-062 §10)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: o `ADR-062` registra que o split v2 pode ter sido informado pela `val` na seleção (`ADR-048`); os números de 90–92% do ONNX dependem de um conjunto possivelmente contaminado.
- **Solução Proposta**: selecionar casos de commits posteriores ao selo v2 (nunca usados em treino/inspeção), selar com manifesto SHA-256, avaliar ONNX/maioria/heurística com CI bootstrap e McNemar, e publicar o relatório.
- **Benefícios Esperados**: número honesto e independente do Sistema 1.
- **Componentes Afetados**: `data/repo_splits/`, `eval/holdout.py`, CLI `eval-holdout --split`, `ADR-062 §9`.
- **Complexidade**: Média (M).
- **Riscos**: `n` pequeno → reportar CI e não concluir além do suportado.
- **Critérios de Aceite**: split v3 selado, relatório reproduzível, decisão documentada de manter/ajustar o selo de 70%.

---

### 🔹 IMP-0123: Denylist `CLI_ONLY` Explícita no Reachability
- **Categoria**: `GOVERNANCE` | `ARCHITECTURE`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-104](docs/pull_requests/PR-CORP-104.md); evidência 2026-12-22: `DEFAULT_CLI_ONLY_ALLOWLIST` (vazia) + detecção de entradas podres no reachability)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limitação Atual**: pendência registrada no `IMP-0054`: módulos novos que legitimamente só fazem sentido na CLI não têm allowlist explícita como existe para `OFFLINE_TOOL`, gerando pressão para "inventar" um elo vivo ou deixar prateleira.
- **Solução Proposta**: `DEFAULT_CLI_ONLY_ALLOWLIST` versionada e justificada (com detecção de entrada podre), mantendo `--strict` reprovando qualquer CLI-only não declarado.
- **Benefícios Esperados**: fecha a última brecha de governança do reachability sem enfraquecer a trava.
- **Componentes Afetados**: `quality/wiring_auditor.py`, `tests/test_runtime_reachability_audit.py`.
- **Complexidade**: Baixa (S).
- **Riscos**: allowlist virar válvula de escape → entradas justificadas e auditoria de entradas podres.
- **Critérios de Aceite**: teste RED→GREEN; repo real continua zero órfãos.

---

### 🔹 IMP-0124: BDD/ATDD — Critérios `Given/When/Then` Executáveis do `grill-me_v2`
- **Categoria**: `QUALITY` | `GOVERNANCE`
- **Status**: `VERIFIED` (merged [PR #140](https://github.com/jonatanciamarro/corporate-engineer/pull/140); Ref: [PR-CORP-106](docs/pull_requests/PR-CORP-106.md); evidência 2026-12-26: RED certificado na Fase 2, GREEN 7 passed na Fase 3, suíte completa **959 passed, 1 skipped** + ruff/mypy/secrets 0 + contracts PASS na Fase 4, CI 5/5 verde no PR)
- **Data de Descoberta**: 2026-12-26
- **Problema / Limitação Atual**: a Fase 1.2 (`grill-me_v2`) extrai requisitos em linguagem natural e a Fase 2 exige TDD, mas não há ponte executável entre os critérios de aceite e os testes RED: nenhum artefato BDD/Gherkin (`pytest-bdd`) existe no pipeline vivo (apenas menção na skill `test-collaboration` da LIBRARY). O SDD atual é informal — ADR + plano + DTOs dispersos, sem rastreabilidade critério→teste→código.
- **Solução Proposta**: converter os critérios de aceite de cada `IMP` em cenários `.feature` (Given/When/Then) gerados/aprovados na Fase 1.2, executados via `pytest-bdd` como o RED da Fase 2; testes de unidade/PBT/mutation existentes continuam como estão. Sem módulo novo órfão: wiring via skill `corp-pipeline` (Fases 1.2/2), workflow `.agents/workflows/pipeline.md` e, se houver checker, `audit --contracts` — módulo de domínio novo só com os 6 elos da Invariante 9 ou declarado `OFFLINE_TOOL` justificado.
- **Benefícios Esperados**: requisito negociado com o humano vira teste executável na mesma linguagem; fecha a rastreabilidade spec→teste do SDD informal; RED honesto desde o aceite, não só da unidade.
- **Componentes Afetados**: `.agents/skills/grill-me_v2/`, `.agents/skills/corp-pipeline/SKILL.md` (Fases 1.2/2), `.agents/workflows/pipeline.md`, `tests/` (cenários), possivelmente `pyproject.toml` (`pytest-bdd`).
- **Complexidade**: Baixa-Média (S-M) — cerimônia, não motor novo.
- **Riscos**: Gherkin virar burocracia/teatro → limitar a MEDIUM/HIGH e a critérios de aceite reais do ticket (fast-path LOW intocado); steps frágeis acoplados à implementação → steps testam comportamento público, nunca internals.
- **Critérios de Aceite**: 1 `IMP` piloto com `.feature` → RED na Fase 2 → GREEN na Fase 3; `audit --contracts`/pre-flight verdes; nenhum módulo CLI-only/órfão novo.

---

### 🔹 IMP-0125: SDD Formal — Artefactos `requirements/design/tasks` Versionáveis com Rastreabilidade
- **Categoria**: `ARCHITECTURE` | `GOVERNANCE`
- **Status**: `VERIFIED` (merged [PR #142](https://github.com/jonatanciamarro/corporate-engineer/pull/142), squash `5ed2714`; Ref: [PR-CORP-108](docs/pull_requests/PR-CORP-108.md); evidência 2026-12-26: grill-me_v2 5 níveis + plan_v2 + Gate 1 CONFIRM, RED 7 failed/1 passed, GREEN 8 passed + contratos-alvo 30 passed, ruff 0, mypy 0, secrets 0, `audit --wiring --strict` PASS, `audit --contracts` sem `spec-traceability`, CI 5/5 verde)
- **Data de Descoberta**: 2026-12-26
- **Problema / Limitação Atual**: o pipeline já é spec-driven na prática (`grill-me_v2` → ADR → `plan_v2` com DTOs `_FrozenDTO`, STRIDE e rollback), mas a spec não é um artefacto único versionável e conferível: plano é artefato de chat (`RequestFeedback`), ADR registra decisões e não requisitos/testes. Não há como auditar mecanicamente "este requisito foi coberto por este teste/código".
- **Solução Proposta**: artefactos por `IMP` (ex.: `docs/specs/IMP-XXXX/{requirements,design,tasks}.md`) gerados a partir do ADR/`plan_v2` no Gate 1, com IDs estáveis de requisito; checker read-only em `audit --contracts` reportando requisito sem teste ou teste sem requisito (WARN inicialmente, BLOCK só após calibração). Deriva do `IMP-0124` (cenários BDD são a camada executável dos requisitos).
- **Benefícios Esperados**: spec auditável e diffável no PR; Gate 1/Gate 2 passam a conferir cobertura de requisitos, não só suíte verde; base para futuro codegen MDD sem adotá-lo agora.
- **Componentes Afetados**: `.agents/skills/plan_v2/`, `.agents/skills/corp-pipeline/SKILL.md` (Fase 1.3/Gate 1), `quality/` (checker de contratos), `docs/specs/`, testes do checker.
- **Complexidade**: Média (M) — artefactos + checker com paridade anti-teatro.
- **Riscos**: spec virar segunda fonte de verdade divergente do ADR → ADR é a decisão, spec é o requisito testável, com link bidirecional obrigatório; custo em tarefas LOW → fast-path dispensado, como nas Fases 1.5–1.7.
- **Critérios de Aceite**: piloto MEDIUM/HIGH com spec versionada e checker reportando órfãos nos dois sentidos; ADR continua fonte das decisões; pre-flight e wiring verdes.

---

### 🔹 IMP-0126: Contract-Driven Externo — Contratos Consumer/Provider das Tools MCP e Hooks
- **Categoria**: `QUALITY` | `INTEGRATION` | `RELIABILITY`
- **Status**: `VERIFIED` (merged [PR #144](https://github.com/jonatanciamarro/corporate-engineer/pull/144), squash `8c7a198`; Ref: [PR-CORP-110](docs/pull_requests/PR-CORP-110.md), turnover [PR-CORP-111](docs/pull_requests/PR-CORP-111.md); evidência 2026-12-27: grill-me_v2 5 níveis + plan_v2 + Gates 1/2 CONFIRM em 2026-12-26, RED fail-closed manifesto ausente 3 failed, GREEN 3 passed (re-verificado localmente pós-merge), ruff/mypy/secrets 0, `audit --wiring --strict` PASS, CI 5/5 verde; ADR-070)
- **Data de Descoberta**: 2026-12-26
- **Problema / Limitação Atual**: os contratos hoje são DTOs Pydantic internos (`_FrozenDTO`) e o `audit --wiring` (64/64) prova fiação, mas nada testa o contrato visto pelo consumidor externo: schemas publicados das 27 tools MCP (`CorporateEngineerMCPServer`), payloads de `.agents/hooks.json`/plugin V2 e paridade harness↔servidor. Um campo renomeado num DTO quebra o harness silenciosamente até o runtime.
- **Solução Proposta**: testes de contrato consumer/provider no estilo Pact (ou equivalente stdlib/Pydantic sem dependência nova, a decidir no Gate 1): gerar/verificar o schema publicado de cada tool MCP e dos eventos de hook contra fixtures versionadas do consumidor; divergência = RED na Fase 4. Reusa `RuntimeReachabilityAudit`/registries como fonte dos consumidores declarados.
- **Benefícios Esperados**: quebra de contrato MCP/hook detectada no pre-flight, não em sessão viva; proteção direta do invariante "100% wired + 100% reachable".
- **Componentes Afetados**: `src/corporate_engineer/mcp/server.py` (registry de tools), `quality/wiring_auditor.py`, `.opencode/plugins/corp-pipeline/`, `.agents/hooks.json`, testes de contrato em `tests/`.
- **Complexidade**: Média (M).
- **Riscos**: fixtures virarem snapshot-teatro que só espelham o código → gerar fixtures de consumidores declarados nos registries, não do schema em si; escopo explodir → começar pelas 27 tools + 5 hooks vivos.
- **Critérios de Aceite**: mutação deliberada de campo de DTO/tool é capturada por teste de contrato (RED→GREEN); pre-flight verde; zero órfãos novos.
---

### ?? IMP-0127: Taxonomia *DD + Matriz de Ado??o por Risco (consolida??o dos pilotos)
- **Categoria**: `GOVERNANCE` | `QUALITY` | `DX`
- **Status**: `VERIFIED` (autorizado 2026-12-27; onda 1 mergeada [PR #147](https://github.com/jonatanciamarro/corporate-engineer/pull/147), `6fb38c4`; onda 2 mergeada [PR #148](https://github.com/jonatanciamarro/corporate-engineer/pull/148), `1e66d94`. Evid?ncia: matriz `docs/standards/dd-taxonomy-matrix.md` can?nica+wiring; spec-traceability calibrado WARN?BLOCK (TDD 8 passed, 0 viola??es baseline); contrato interno DTO `ContractAuditReport`/`ContractViolation` RED?GREEN no manifesto consumer; ruff/mypy/secrets 0; CI 5/5 verde nos dois PRs).
- **Data de Descoberta**: 2026-12-27
- **Problema / Limita??o Atual**: o projeto j? tem m?ltiplos m?todos *DD vivos (TDD/Shift-Left; EDD scorecard ADR-005; Evidence-Driven ADR-059; BDD/ATDD IMP-0124; SDD formal IMP-0125 com checker `spec-traceability` em WARN; Contract-Driven MCP/hooks IMP-0126; PBT Hypothesis; MutationTestingEngine + nightly; Chaos herm?tico), mas a ado??o est? fragmentada e dependente de mem?ria: n?o existe taxonomia can?nica "quando usar qual m?todo" nem matriz por tier de risco (LOW/MEDIUM/HIGH) que diga o que ? obrigat?rio vs opcional. Pilotos recentes (IMP-0124/0125/0126) ainda n?o viraram padr?o operacional.
- **Solu??o Proposta**: (1) publicar uma taxonomia/matriz *DD ? tier de risco (doc em `docs/standards/dd-taxonomy-matrix.md` + refer?ncia no `corp-pipeline`/Gate 1) definindo gatilhos objetivos (ex.: BDD obrigat?rio para MEDIUM/HIGH; spec-traceability sobe de WARN?BLOCK ap?s N pilotos calibrados; contrato consumer/provider obrigat?rio para qualquer mudan?a de schema MCP/hook/DTO p?blico). (2) consolidar pilotos: tornar BDD o caminho default de MEDIUM/HIGH no `grill-me_v2`/Fase 2; calibrar o checker SDD com specs reais e promover a BLOCK s? com evid?ncia; estender o manifesto de contrato (IMP-0126) aos DTOs internos de fronteira entre dom?nios quando houver consumidor declarado. Sem c?digo novo ?rf?o ? s? wiring em skills/workflow/checker existente ou m?dulo declarado.
- **Benef?cios Esperados**: reduz duplica??o/teatro entre m?todos; transforma pilotos em pol?tica expl?cita e audit?vel; melhora onboarding ("qual *DD uso aqui?") e previsibilidade de Gate 1/2.
- **Componentes Afetados**: `.agents/skills/corp-pipeline/SKILL.md`, `.agents/skills/grill-me_v2/`, `.agents/skills/plan_v2/`, `.agents/workflows/pipeline.md`, `src/corporate_engineer/quality/` (calibra??o spec-traceability / extens?o contrato), `docs/` (matriz), `tests/`.
- **Complexidade**: M?dia (M) ? governan?a + calibra??o de checkers existentes.
- **Riscos**: virar burocracia (mitigar: fast-path LOW isento; ado??o por tier); promover WARN?BLOCK sem calibra??o gera falso positivo (mitigar: crit?rio de N pilotos verdes + medi??o de ?rf?os antes/depois); escopo inchar (mitigar: uma frente por onda).
- **Crit?rios de Aceite**: matriz publicada e referenciada pelo pipeline; BDD aplicado por padr?o em pelo menos 1 IMP MEDIUM/HIGH real; decis?o documentada de calibra??o do spec-traceability (promover ou manter WARN) com evid?ncia; contrato estendido a pelo menos 1 fronteira interna com RED?GREEN; pre-flight/wiring verdes.

---

### ?? IMP-0128: Threat/Abuse-Driven ? STRIDE do Gate 1 vira abuso-caso execut?vel
- **Categoria**: `SECURITY` | `QUALITY` | `GOVERNANCE`
- **Status**: `VERIFIED` (mergeado [PR #149](https://github.com/jonatanciamarro/corporate-engineer/pull/149), `af262a1`; threat-traceability wired em docs/all; piloto THR-IMP-0128-01/02 com abuse-cases RED?GREEN; baseline 18?19; CI 5/5 verde; turnover PR #151).
- **Data de Descoberta**: 2026-12-27
- **Problema / Limita??o Atual**: o `plan_v2` j? exige modelagem STRIDE (Se??o 4) e o pipeline tem Red Team/Transcendence (Fases 1.5?1.7), mas as amea?as ficam como an?lise textual no plano ? n?o viram artefato execut?vel. N?o h? garantia mec?nica de que uma amea?a STRIDE identificada no Gate 1 foi coberta por teste de abuso/seguran?a no Gate 2; a verifica??o depende de revis?o humana.
- **Solu??o Proposta**: estender o fluxo SDD/BDD para seguran?a: para cada amea?a STRIDE aceita no Gate 1 (MEDIUM/HIGH), gerar um abuse-case rastre?vel (cen?rio Given/When/Then ou teste `tests/security/`/contrato) que falha enquanto a mitiga??o n?o existe (RED) e passa com a mitiga??o (GREEN). Checker read-only (WARN inicial) em `audit --contracts` reportando amea?a STRIDE sem evid?ncia de teste/mitiga??o vinculada (reusa IDs/estrutura do spec-traceability IMP-0125). Fast-path LOW isento.
- **Benef?cios Esperados**: fecha o ciclo "amea?a modelada ? controle verificado"; reduz regress?o de seguran?a; torna o Red Team/STRIDE audit?vel como o BDD tornou crit?rios de aceite.
- **Componentes Afetados**: `.agents/skills/plan_v2/`, `.agents/skills/corp-pipeline/SKILL.md` (Gate 1/Gate 2), `src/corporate_engineer/quality/` (checker de rastreabilidade amea?a?teste), `docs/specs/` ou artefato de amea?a, `tests/security/`.
- **Complexidade**: M?dia (M).
- **Riscos**: checklist STRIDE virar teatro de papel (mitigar: s? amea?a aceita vira caso obrigat?rio, e o caso precisa ser execut?vel/RED?GREEN); explos?o de casos (mitigar: limitar a MEDIUM/HIGH e ?s amea?as com a??o concreta); acoplamento fr?gil (mitigar: testar comportamento/contrato, n?o implementa??o).
- **Crit?rios de Aceite**: 1 IMP MEDIUM/HIGH piloto com amea?a STRIDE rastreada a teste de abuso RED?GREEN; checker reporta amea?a sem evid?ncia (WARN) com zero falsos positivos no piloto; pre-flight/wiring verdes.

---

### ?? IMP-0129: DDD-lite ? Linguagem Ub?qua dos Dom?nios + Checker de Drift de Termos
- **Categoria**: `ARCHITECTURE` | `QUALITY` | `DX`
- **Status**: `VERIFIED` (mergeado [PR #150](https://github.com/jonatanciamarro/corporate-engineer/pull/150), `0b227cf`; gloss?rio ub?quo 10 dom?nios + `glossary-drift` WARN (lista curada, 0 falsos positivos) wired em docs/all; extra??o `traceability_contracts.py` para budget estrutural; 30 passed; CI 5/5 verde; turnover PR #151).
- **Data de Descoberta**: 2026-12-27
- **Problema / Limita??o Atual**: os dom?nios de modelo j? foram separados (`models/` em 10 subdom?nios, IMP-0072/ADR-061) e o c?digo usa DTOs tipados, mas n?o existe gloss?rio de linguagem ub?qua expl?cito (termo de neg?cio ? nome can?nico no c?digo/DTO/m?dulo). Isso permite drift sem?ntico silencioso (mesmo conceito com nomes diferentes; nomes parecidos para conceitos diferentes), dificulta onboarding e enfraquece specs/ADRs.
- **Solu??o Proposta**: DDD-lite (sem reestrutura??o de bounded contexts): (1) criar gloss?rio versionado (`docs/glossary-ubiquitous-language.md`) mapeando termos can?nicos ? m?dulos/DTOs/comandos; (2) checker read-only em `audit --contracts` (WARN) que detecta termos proibidos/sin?nimos conhecidos fora do can?nico em nomes p?blicos de DTO/comando/tool (lista pequena e curada, sem NLP). Sem renomea??es em massa na primeira onda.
- **Benef?cios Esperados**: nomea??o consistente entre spec/ADR/c?digo/CLI/MCP; onboarding mais r?pido; reduz ambiguidade em prompts do swarm e em specs SDD.
- **Componentes Afetados**: `docs/` (gloss?rio), `src/corporate_engineer/models/` (refer?ncia), `src/corporate_engineer/quality/` (checker WARN), `tests/`.
- **Complexidade**: Baixa (S) ? documenta??o + checker l?xico simples.
- **Riscos**: checker lexical gerar ru?do (mitigar: lista curada pequena, WARN only, sem bloqueio; expandir s? com evid?ncia); gloss?rio virar documento morto (mitigar: referenciado por ADR/plan_v2 e validado no checker); confundir com "big-bang DDD" (mitigar: escopo expl?cito = gloss?rio + checker, zero refactor de contexto).
- **Crit?rios de Aceite**: gloss?rio publicado com termos dos 10 dom?nios e fronteiras MCP/CLI; checker WARN com lista curada e testes (falso positivo conhecido = 0 no baseline); nenhuma renomea??o breaking; pre-flight/wiring verdes.

---

### ?? IMP-0131: Diff-coverage gate (cobertura nas linhas alteradas)
- **Categoria**: `QUALITY` | `CI`
- **Status**: `VERIFIED` (mergeado [PR #152](https://github.com/jonatanciamarro/corporate-engineer/pull/152), `bf31b64`, + follow-up [PR #157](https://github.com/jonatanciamarro/corporate-engineer/pull/157), `abb56bd`; diff-coverage gate ativo no CI; CI 5/5 verde; turnover 2026-12-29).
- **Data de Descoberta**: 2026-12-28
- **Problema / Limitacao Atual**: o piso global de cobertura e 87% (`IMP-0108`), mas codigo novo pode entrar com baixa cobertura desde que a media global nao caia.
- **Solucao Proposta**: gate em CI/pre-flight que mede cobertura apenas nas linhas alteradas (diff-cover sobre `coverage.xml` ja gerado por `IMP-0104`), com piso configuravel para linhas novas em `src/` (WARN inicial, BLOCK apos calibracao). Fast-path LOW apenas avisa.
- **Beneficios Esperados**: impede regressao de cobertura em codigo novo sem punir legado.
- **Componentes Afetados**: `pyproject.toml`/deps dev (avaliar), `.github/workflows/ci.yml`, `quality/` ou script de contrato, testes.
- **Complexidade**: Baixa-Media (S-M).
- **Riscos**: ruido em arquivos gerados/formatacao; mitigar escopo apenas `src/` e baseline calibrado.
- **Criterios de Aceite**: PR com linha nova em `src/` sem teste falha no gate de diff-coverage; alteracao apenas em docs nao falha; evidencia em CI.

---

### ?? IMP-0132: Contrato de higiene UTF-8/encoding para docs canonicos
- **Categoria**: `QUALITY` | `GOVERNANCE` | `DX`
- **Status**: `VERIFIED` (mergeado [PR #155](https://github.com/jonatanciamarro/corporate-engineer/pull/155), `0278c6a`; checker encoding-hygiene + wiring em docs/all; CI 5/5 verde; turnover 2026-12-29).
- **Data de Descoberta**: 2026-12-28
- **Problema / Limitacao Atual**: arquivos canonicos (`improvement-backlog.md`, `docs/standards/dd-taxonomy-matrix.md`) ja apresentam mojibake/bytes quebrados observados na pratica, o que corrompe leitura, diffs e rastreabilidade de IDs.
- **Solucao Proposta**: checker deterministico em `audit --contracts` (WARN inicial, promovivel) que varre arquivos canonicos (`state.md`, `.agents/orchestration/improvement-backlog.md`, `docs/standards/`, `docs/specs/`, `docs/adr/`) e reporta U+FFFD, BOM indevido e padroes comuns de mojibake; sem autofix automatico (apenas relatorio). Opcional script de normalizacao explicito.
- **Beneficios Esperados**: previne corrupcao silenciosa de governanca/specs; melhora diffs e confiabilidade de checkers textuais.
- **Componentes Afetados**: `src/corporate_engineer/quality/traceability_contracts.py` ou modulo dedicado, `contract_enforcer.py`, testes, docs canonicos afetados.
- **Complexidade**: Baixa (S).
- **Riscos**: falso positivo em texto legitimo; mitigar lista curada de padroes e modo WARN inicial com baseline.
- **Criterios de Aceite**: arquivo com U+FFFD/BOM/padrao mojibake e reportado; arquivo limpo passa; checker wired em `audit --contracts`/`docs` scope; testes RED->GREEN.

---

### ?? IMP-0133: Gate de evidencia no PR (DoD mecanico)
- **Categoria**: `GOVERNANCE` | `QUALITY` | `DX`
- **Status**: `VERIFIED` (mergeado [PR #158](https://github.com/jonatanciamarro/corporate-engineer/pull/158), `beef98f`; checker pr-evidence WARN + wiring docs/all; CI 5/5 verde; turnover 2026-12-29).
- **Data de Descoberta**: 2026-12-28
- **Problema / Limitacao Atual**: o pipeline exige RED/GREEN, tier de risco e gates no PR, mas a verificacao e manual e sujeita a esquecimento.
- **Solucao Proposta**: contrato `pr-evidence` (WARN inicial) que valida corpo de `docs/pull_requests/PR-*.md` (ou template) quanto a presenca de `Closes #IMP-XXXX` (quando aplicavel), secao RED/GREEN, tier de risco e resultado de gates. Integrar ao `audit --contracts`.
- **Beneficios Esperados**: DoD verificavel e consistente; reduz PR incompleto.
- **Componentes Afetados**: `contract_enforcer.py`, templates/docs PR, testes.
- **Complexidade**: Baixa-Media (S-M).
- **Riscos**: bloquear PRs de chore/turnover; mitigar escopo por tipo e modo WARN inicial.
- **Criterios de Aceite**: PR doc sem evidencia falha no checker; doc completo passa; sem falsos positivos nos PRs de turnover existentes.

---

### ?? IMP-0134: Pre-push fast opcional por blast radius (mantendo CI strict)
- **Categoria**: `DX` | `CI` | `RELIABILITY`
- **Status**: `APPROVED` (aprovado pelo usuario em 2026-12-28; implementar apos priorizacao)
- **Data de Descoberta**: 2026-12-28
- **Problema / Limitacao Atual**: pre-push roda strict smoke completo e e lento em maquinas com pouca RAM (ja mitigado por `IMP-0113/0087`), reduzindo fluidez local.
- **Solucao Proposta**: modo opcional `CORP_PREPUSH_MODE=fast` que roda `test-surgical` (blast radius do diff) + contratos/wiring/secret scan; default permanece strict. CI continua strict completo como gate obrigatorio.
- **Beneficios Esperados**: feedback local mais rapido sem enfraquecer o gate real.
- **Componentes Afetados**: `scripts/git-hooks/pre-push`, `cli`/`quality/surgical_runner.py`, docs/runbook.
- **Complexidade**: Media (M).
- **Riscos**: falso negativo local; mitigar mantendo CI strict obrigat?rio e default strict.
- **Criterios de Aceite**: modo fast seleciona testes por diff; modo default inalterado; CI permanece strict; documentado no RUNBOOK.

---

### ?? IMP-0135: Politica de quarentena de testes flaky com prazo
- **Categoria**: `QUALITY` | `RELIABILITY` | `CI`
- **Status**: `VERIFIED` (mergeado [PR #156](https://github.com/jonatanciamarro/corporate-engineer/pull/156), `0c86d13`; flaky-quarantine contract + wiring; CI 5/5 verde; turnover 2026-12-29).
- **Data de Descoberta**: 2026-12-28
- **Problema / Limitacao Atual**: `flaky-nightly` (`IMP-0119`) detecta flakiness, mas nao ha politica mecanica de quarentena/rastreio com dono e prazo.
- **Solucao Proposta**: arquivo versionado `tests/flaky_quarantine.toml` (teste, motivo, issue/IMP, data limite) + contrato WARN que acusa quarentena expirada/sem dono; nightly apenas reporta evidencias.
- **Beneficios Esperados**: flake vira divida rastreada com prazo, nao ruido normalizado.
- **Componentes Afetados**: `tests/`, `quality/contract_enforcer.py` (ou checker dedicado), workflow nightly, testes.
- **Complexidade**: Baixa (S).
- **Riscos**: quarentena virar esconderijo; mitigar prazo obrigatorio e visibilidade no report.
- **Criterios de Aceite**: entrada expirada/sem dono e reportada; entrada valida passa; checker wired em docs/contracts scope.

---

### ?? IMP-0130: MDD-lite ? Scaffold deterministico a partir da spec SDD (sem codegen de logica)
- **Categoria**: `DX` | `QUALITY` | `GOVERNANCE`
- **Status**: `VERIFIED` (mergeado [PR #154](https://github.com/jonatanciamarro/corporate-engineer/pull/154), `9c9ece1`; spec-scaffold CLI + DTOs + refiner/allowlist; 6 testes verdes; CI 5/5 verde; turnover 2026-12-29).
- **Data de Descoberta**: 2026-12-27
- **Problema / Limitacao Atual**: SDD formal esta calibrado (spec-traceability BLOCK, pilotos IMP-0124/0125/0126 verdes, matriz IMP-0127). Porem a passagem spec -> inicio de TDD ainda e manual: o dev/agent precisa criar arquivo de teste, citar REQ IDs, esbocar DTOs/interfaces e lembrar os 6 elos. Isso gasta tempo e permite esquecimento (REQ sem teste stub, elo faltante) justamente no ponto que o SDD ja tornou explicito.
- **Solucao Proposta**: MDD-lite deterministico (sem LLM/codegen de logica de negocio): comando read-only `spec-scaffold --spec docs/specs/IMP-XXXX` (ou `audit --scaffold`) que le `requirements/design/tasks` e produz um relatorio/artefato de scaffold: (1) lista de REQ IDs e o stub de teste esperado (nome de arquivo + marcadores `REQ-IMP-XXXX-NN`), (2) checklist dos 6 elos derivado do design (DTO/export/CLI/refiner/wiring/reachability) com status presente/ausente, (3) avisos de design sem requisito e requisito sem item de task. Modo `--write` opcional cria APENAS stubs faltantes (nunca sobrescreve; falha se arquivo existe) e somente sob flag explicita. Sem geracao de logica, sem modificar src/ automaticamente.
- **Beneficios Esperados**: reduz atrito spec->RED; torna o "primeiro passo" deterministico e auditavel; reaproveita spec-traceability/IDs ja existentes; diminui esquecimentos de wiring.
- **Componentes Afetados**: `src/corporate_engineer/quality/` (ou modulo pequeno novo com 6 elos), `cli/commands/` (subcomando), `tests/`, `docs/specs/` (consumo read-only).
- **Complexidade**: Baixa-Media (S-M).
- **Riscos**: virar codegen magico/teatro (mitigar: output deterministico, sem logica de negocio, no-overwrite, modo read-only default); modulo orfao (mitigar: 6 elos completos ou OFFLINE_TOOL declarado - preferir wiring real via CLI+audit); confundir com MDD pesado (mitigar: escopo = scaffold/checklist, nao geracao de implementacao).
- **Criterios de Aceite**: dado um spec dir real (IMP-0125/0128), o comando reporta REQ IDs + checklist 6 elos com resultado deterministico; `--write` cria stub faltante sem sobrescrever; pre-flight/wiring verdes; nenhum src/ gerado automaticamente.

---

### ?? IMP-0136: Executor real de codigo injetavel no `cli run` (live ponta a ponta ate Gate 2)
- **Categoria**: `AUTOMATION` | `RELIABILITY` | `CAPABILITY`
- **Status**: `VERIFIED` (mergeado [PR #161](https://github.com/jonatanciamarro/corporate-engineer/pull/161), `a4fed14`; Gate 1 CONFIRM; ADR-071 + spec IMP-0136 + executor OpenCode + wiring CLI/graph; CI/pre-push smoke verde)
- **Prioridade**: P0 (diagnostico arquitetural do pipeline Fase 0 -> Gate 2, 2026-12-29)
- **Data de Descoberta**: 2026-12-29
- **Problema / Limitacao Atual**: `handle_run` (`cli/commands/orchestrator.py`) chama `graph.run_pipeline(...)` sem `code_executor`; em `run_pipeline` (`orchestrator/graph.py`) `no_executor = (not dry_run) and (code_executor is None)`; `run_implement_audit_loop` (`orchestrator/graph_phases.py`) encerra em `SIMULATED_NO_EXECUTOR` na fase AUDIT. Na pratica, `cli run` live (sem `--dry-run`) nunca alcanca o Gate 2/DELIVER; so `--dry-run` ou chamada Python com executor (usada em testes) completa o ciclo. O `ASTSelfHealingFixer` da Fase 3 apenas corrige AST de arquivos existentes; nao implementa a mudanca pedida.
- **Solucao Proposta**: definir no Gate 1 um contrato explicito de `CodeExecutor` para a CLI (ex.: flag `--executor` com adaptadores `opencode`/`command`/`patch`) que recebe o prompt/spec e devolve `list[CodeDiff]`/patch aplicado com validacao de caminho e escopo; manter `ASTSelfHealingFixer` como pos-passo deterministico e `--dry-run` como simulacao honesta. Sem executor configurado, falhar cedo e fail-closed com mensagem acionavel antes das fases caras (preservando o status honesto). O adapter novo deve cumprir os 6 elos (DTOs, `__all__`, CLI, refiner, wiring audit e disparo real).
- **Beneficios Esperados**: pipeline live de ponta a ponta pela CLI ate Gate 2/DELIVER; elimina execucao desperdicada quando nao ha executor; restaura o contrato "live = execucao real".
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/graph.py`, `orchestrator/graph_phases.py`, `cli/commands/orchestrator.py`, `models/orchestration.py` (se novo DTO/config), `tests/test_runtime_honesty_and_wiring.py`, docs/workflow.
- **Complexidade**: Alta (L).
- **Riscos**: executor executar codigo/LLM sem sandbox ou vazar segredos (mitigar path guard, confirmacao de escopo, secret scan/PreToolUse, timeout e logs sanitizados); acoplamento a um harness unico (mitigar interface plugavel + adaptador command); sobreposicao com o auto-healer PostToolUse (definir fronteira e ordem).
- **Criterios de Aceite**: teste RED->GREEN prova que `cli run` live sem executor falha cedo com acao clara (sem rodar fases caras) e que `run_pipeline` com executor fake chega ao Gate 2/DELIVER; `cli run --executor ...` aplica alteracao real em workspace de teste e alcanca o Gate 2; `--dry-run` permanece inalterado; testes de seguranca (path traversal/segredo) verdes; pre-flight/wiring/reachability verdes; 6 elos completos.

---

### ?? IMP-0137: Contratos, orcamento estrutural e reachability strict no AUDIT/pre-Gate 2
- **Categoria**: `QUALITY` | `GOVERNANCE` | `RELIABILITY`
- **Status**: `IMPLEMENTED` (Gate 1 CONFIRM 2026-12-30; branch feat/IMP-0137-strict-audit-contracts; strict audit bloqueia contracts docs-safe + structure + reachability)
- **Prioridade**: P0 (diagnostico arquitetural do pipeline Fase 0 -> Gate 2, 2026-12-29)
- **Data de Descoberta**: 2026-12-29
- **Problema / Limitacao Atual**: `_run_audit_checks` (`orchestrator/graph_phases.py`) cobre apenas secret scan, wiring audit com `strict_reachability=False` (`quality/gate.py`), suite completa somente se `strict_audit`, scorecard e probes. Ficam fora do AUDIT->Gate 2: `ContractEnforcer` (branch/state/PR/ADR/registry/spec/threat/glossary/encoding/flaky/pr-evidence), `QualityGateRunner.run_structure_audit()` (`StructuralBudgetAuditor` com baseline ratchet) e reachability estrita; esses checks so rodam em `audit --contracts/--structure/--wiring`, hook Stop ou CI. O pipeline pode aprovar no Gate 2 codigo que quebra contrato de governanca/orcamento ou deixa modulo inalcancavel.
- **Solucao Proposta**: promover no AUDIT/pre-Gate 2 reutilizando `QualityGateRunner`/`ContractEnforcer` sem duplicar logica: (a) wiring com `strict_reachability=True` (sempre ou em strict); (b) `run_structure_audit()` e `ContractEnforcer.audit(scope=...)` em `strict_audit` (ou default com opt-out), escolhendo escopos coerentes com o runtime (`branch-discipline`/`pr-document`/`state-sync` dependem de git/branch e WARNs anexados nao bloqueiam); (c) falha BLOCK entra no loop de reparo (ate 3 tentativas) e bloqueia o Gate 2, com relatorio completo em `details`. O Gate 1 decide default/opt-out e o conjunto de escopos.
- **Beneficios Esperados**: barreira unica de qualidade antes do Gate 2; fecha a lacuna entre pre-flight/CI e pipeline; evita PR que falha CI localmente; orcamento estrutural e contratos passam a valer no fluxo automatico.
- **Componentes Afetados**: `orchestrator/graph_phases.py`, `quality/gate.py` (helper se necessario), `quality/contract_enforcer.py` (sem alterar semantica), testes do grafo/quality, docs.
- **Complexidade**: Media (M).
- **Riscos**: `state-dirty`/`branch-discipline`/`pr-document` mal calibrados bloquearem execucao legitima em branch de trabalho (mitigar mapear escopos/severidades; WARN nao bloqueia; branch discipline so BLOCK em main); custo do audit `all` em runs frequentes (mitigar default so strict ou escopos enxutos e medir); autobloqueio por `state.md` desatualizado durante o run (mitigar escopo/ordem).
- **Criterios de Aceite**: testes RED->GREEN provam que violacao BLOCK de contrato (ex.: ADR duplicado/registry drift), `baseline_growth` estrutural ou modulo orfao de reachability faz o AUDIT falhar e impede o Gate 2; workspace limpo passa; WARNs aparecem em `details` sem bloquear; `--dry-run`/fast-path seguem deterministicos; pre-flight/wiring verdes.

---

### ?? IMP-0138: Phase-contract audit no run real (captura de eventos e bloqueio antes do Gate 2)
- **Categoria**: `QUALITY` | `GOVERNANCE` | `OBSERVABILITY`
- **Status**: `IMPLEMENTED` (Gate 1 CONFIRM 2026-12-30; branch feat/IMP-0138-phase-contract-runtime; capture no run_pipeline + bloqueio antes do Gate 2) (aprovado pelo usuario em 2026-12-29 apenas para registro; implementacao exige Gate 1)
- **Prioridade**: P0 (diagnostico arquitetural do pipeline Fase 0 -> Gate 2, 2026-12-29)
- **Data de Descoberta**: 2026-12-29
- **Problema / Limitacao Atual**: `PhaseEventRecorder` (`quality/phase_contract.py`) so grava em `ContextVar` quando `capture()` esta ativo; `run_pipeline` nao abre `capture()`, entao os `record()` de Fase 0, Gate 1, Gate 2 e `GATE_2/audit` viram no-op em producao. `PhaseContractAuditor.audit()` somente e chamado em `run_full_probe`/`run_gate_probe` (`audit --phases`/MCP `phase_contract`), que simulam os passos em vez de auditar a execucao real; uma VIOLATION de ordem/ausencia (ex.: Gate 2 sem audit) nao bloqueia o pipeline real.
- **Solucao Proposta**: envolver `run_pipeline` (e/ou `run_pipeline_loop`) em `with PhaseEventRecorder().capture() as events:` e executar `PhaseContractAuditor(...).audit(events)` antes do Gate 2; expor `details["phase_contract"]` e bloquear/negar o Gate 2 em `VIOLATION` (mapeando para status terminal existente ou novo a decidir no Gate 1). Opcionalmente registrar tambem eventos de 1.5-1.7/2/3/4 se as regras forem estendidas. Manter os probes atuais para diagnostico.
- **Beneficios Esperados**: invariantes de ordem viram runtime check real; auditoria deixa de depender de probe sintetico; evidencia da execucao real fica no relatorio do run.
- **Componentes Afetados**: `orchestrator/graph.py`, `orchestrator/graph_phases.py`, `quality/phase_contract.py`, `models/quality.py` (se status novo), testes.
- **Complexidade**: Baixa-Media (S-M).
- **Riscos**: bloquear runs que legitimamente param antes do Gate 2 (mitigar auditar apenas quando o Gate 2 for alcancado; eventos parciais nao violam as regras atuais); falsa confianca se `capture` nao cobrir threads/async (mitigar propagar contexto); alteracao de contrato publico exige atualizar manifesto MCP/consumer se `PhaseContractReport` mudar (mitigar preservar shape).
- **Criterios de Aceite**: RED prova que o run real sem captura perde eventos (0 eventos) e que apos a mudanca `details["phase_contract"]` contem eventos e PASS; cenario sintetico de violacao (ex.: Gate 2 advisory antes de audit) bloqueia o Gate 2/retorna VIOLATION; fluxo normal dry-run/live com executor continua PASS; pre-flight/wiring verdes.

---

### ?? IMP-0139: `--strict-audit` default true na CLI e timeout coerente no AUDIT do grafo
- **Categoria**: `DX` | `QUALITY` | `RELIABILITY`
- **Status**: `IMPLEMENTED` (Gate 1 CONFIRM 2026-12-30; branch feat/IMP-0139-strict-audit-default; default strict live + --no-strict-audit + timeout 900s no audit)
- **Prioridade**: P1 (diagnostico arquitetural do pipeline Fase 0 -> Gate 2, 2026-12-29)
- **Data de Descoberta**: 2026-12-29
- **Problema / Limitacao Atual**: `run_pipeline` tem `strict_audit=True` por default (`orchestrator/graph.py`), mas o parser CLI `--strict-audit` e `store_true` (default False) e `handle_run` faz `getattr(args, "strict_audit", False)` (`cli/commands/orchestrator.py`), passando False quando a flag nao e digitada. Resultado: `cli run` roda o AUDIT sem suite completa, sem bloquear por wiring e sem bloquear scorecard. Alem disso `_run_audit_checks` chama `run_tests()` sem `timeout`/`marker` (`graph_phases.py`), caindo no default de 120s (`quality/gate.py`), enquanto a suite completa local leva ~326s (a CLI `audit --strict` usa `DEFAULT_FULL_SUITE_TIMEOUT_SECONDS=900`). Ligar strict sem ajustar o timeout causaria timeout falso.
- **Solucao Proposta**: alinhar CLI e API: default `strict_audit=True` na CLI com opt-out explicito `--no-strict-audit` (ou `--fast-audit`), preservando `--strict-audit` por compatibilidade; no AUDIT do grafo usar `resolve_test_timeout(default_timeout=DEFAULT_FULL_SUITE_TIMEOUT_SECONDS)` e opcionalmente `marker`/tier configuravel (ex.: `--test-marker` repassado do CLI) e workers via env existente. Documentar o trade-off custo x rigor e manter fast-path no dry-run.
- **Beneficios Esperados**: CLI com o mesmo rigor default da API/CI; evita auditoria vazia por esquecimento de flag; timeout coerente com a suite real e menos falha falsa.
- **Componentes Afetados**: `cli/commands/orchestrator.py`, `orchestrator/graph.py`/`orchestrator/graph_phases.py`, `quality/gate.py` (reuso de constantes/helper), testes CLI/grafo, docs/workflow.
- **Complexidade**: Baixa (S).
- **Riscos**: runs locais ficam muito mais lentos por default (mitigar `--no-strict-audit`, marker smoke configuravel, dry-run fast e documentacao); testes existentes que assumem default False precisam ajuste explicito (mitigar atualizar com intencao); timeout de 900s pode mascarar travamento (mitigar log de elapsed e `CORP_TEST_TIMEOUT`).
- **Criterios de Aceite**: `cli run` sem flags executa AUDIT strict (testes + wiring strict + scorecard bloqueante); `--no-strict-audit` restaura o comportamento fast; `--strict-audit` continua aceito por compatibilidade; `_run_audit_checks` usa timeout de suite completa/`CORP_TEST_TIMEOUT` e marker configuravel; testes RED->GREEN cobrem default e opt-out; pre-flight verdes.

---

### ?? IMP-0140: BDD/ATDD executavel na Fase 2 (TDD) do grafo para MEDIUM/HIGH
- **Categoria**: `QUALITY` | `ORCHESTRATOR` | `GOVERNANCE`
- **Status**: `SAVED_NOT_APPROVED` (aprovado pelo usuario em 2026-12-29 apenas para registro; implementacao exige Gate 1)
- **Prioridade**: P1 (diagnostico arquitetural do pipeline Fase 0 -> Gate 2, 2026-12-29)
- **Data de Descoberta**: 2026-12-29
- **Problema / Limitacao Atual**: ADR-068/IMP-0124 define BDD/ATDD (`pytest-bdd`, `.feature` em `tests/features/`, steps em `tests/step_defs/`) como obrigatorio por padrao para MEDIUM/HIGH na matriz DD (`docs/standards/dd-taxonomy-matrix.md`), mas `run_tdd_phase` (`orchestrator/graph_phases.py`) so descobre arquivos alterados/testes afetados ou escolhe `spec.tdd_test_scenarios[0]`/`tests/test_<ticket>.py` e chama `graph.step_tdd`; nao gera/valida `.feature` nem executa `pytest-bdd`. O `spec_scaffold` (IMP-0130) ficou apenas na CLI e nao e consumido pelo grafo. O pipeline pode ir a GREEN sem nenhum cenario Gherkin executavel em tarefas MEDIUM/HIGH.
- **Solucao Proposta**: integrar na Fase 2 (TDD) um passo deterministico para MEDIUM/HIGH: usar `spec_scaffold` em modo read-only para listar REQ IDs/stubs esperados e localizar `.feature`/`step_defs` impactados; incluir `.feature` afetados no alvo do RED/GREEN (via `pytest-bdd`); se a matriz exigir BDD e nao houver cenario/step para os criterios da spec, falhar ou avisar explicitamente antes do IMPLEMENT (gerar stub minimo somente se Gate 1 autorizar `--write`). Manter LOW no fast-path. O Gate 1 decide a fronteira (bloqueante vs aviso) e o mapeamento para specs sem `.feature`.
- **Beneficios Esperados**: criterios de aceite viram testes executaveis no pipeline real; fecha a lacuna entre matriz DD/skills e execucao; reaproveita `spec_scaffold` existente.
- **Componentes Afetados**: `orchestrator/graph_phases.py`, `quality/surgical_runner.py` (se descoberta), `quality/spec_scaffold.py` (reuso/ajuste), `cli`/refiner (se novos campos/repasses), testes BDD, docs.
- **Complexidade**: Media (M).
- **Riscos**: BDD obrigatorio travar tasks sem criterios Gherkin (mitigar gate por risk_level e fallback explicito); steps `.feature` acoplados a paths/repo (mitigar descoberta por mudanca/impacto e contratos deterministicos); duplicar testes pytest e BDD (mitigar um cenario por criterio de aceite); `spec_scaffold` alterar `src` indevidamente (manter read-only por default).
- **Criterios de Aceite**: teste RED->GREEN prova que `run_tdd_phase` para MEDIUM/HIGH com `.feature`/spec inclui o cenario BDD no alvo e que ausencia de BDD exigido gera bloqueio/aviso conforme a decisao do Gate 1; LOW segue sem BDD; `spec_scaffold` reutilizado sem codegen de logica; pre-flight/wiring verdes.

---

### ?? IMP-0141: Eliminar execucao duplicada do loop dialetico em MEDIUM/HIGH
- **Categoria**: `EFFICIENCY` | `ORCHESTRATOR` | `RELIABILITY`
- **Status**: `SAVED_NOT_APPROVED` (aprovado pelo usuario em 2026-12-29 apenas para registro; implementacao exige Gate 1)
- **Prioridade**: P1 (diagnostico arquitetural do pipeline Fase 0 -> Gate 2, 2026-12-29)
- **Data de Descoberta**: 2026-12-29
- **Problema / Limitacao Atual**: em MEDIUM/HIGH o loop adversarial roda duas vezes no mesmo run: `ProactiveAnticipator.anticipate_with_spec` (chamado por `run_planning_dialectic_phase`) executa `_run_dialectical_stress_test` -> `run_dialectical_loop` na Fase 0 (`orchestrator/anticipator.py`) e, em seguida, `run_planning_dialectic_phase` executa `AdversarialLoopCoordinator.run_dialectical_loop` de novo (`orchestrator/graph_phases.py`) sobre o mesmo plano/risco. Os vereditos podem divergir (um alimenta o resumo do hook/antecipacao e outro alimenta 1.5-1.7/Gate 1), custando tempo/probes/LLM duplicados.
- **Solucao Proposta**: fonte unica de verdade para o veredito adversarial por run: (a) reutilizar o `DialecticalLoopResult` da Fase 0 nas Fases 1.5-1.7 (via `PlanningPhaseOutcome`/contexto do plano) ou (b) no caminho do pipeline, fazer a Fase 0 apenas montar refiner/contexto/risco e delegar o loop adversarial unico para a Fase 1.5, mantendo o hook `proactive_advisor` funcional (resumo leve/derivado). Garantir que `step_red_team`/`step_transcend`/`step_reverify` e checkpoints continuem recebendo o mesmo resultado.
- **Beneficios Esperados**: metade do custo/latencia adversarial em MEDIUM/HIGH; um veredito consistente entre Fase 0, Gates, hooks e `details`; menos chamadas LLM/probes; reduz risco de contradicao.
- **Componentes Afetados**: `orchestrator/anticipator.py`, `orchestrator/graph_phases.py`, `orchestrator/hooks_runner.py`, testes de antecipator/grafo/hooks.
- **Complexidade**: Media (M).
- **Riscos**: quebrar contrato do hook PreInvocation ou de `anticipate_with_spec` (mitigar testes de hooks e compatibilidade de assinatura); perder resumo adversarial no hook se remover da Fase 0 (mitigar manter resumo derivado do resultado unico); ordem de `phase_history`/checkpoints mudar (mitigar preservar transicoes FSM e testar).
- **Criterios de Aceite**: teste com spy/contador prova que run MEDIUM/HIGH executa `run_dialectical_loop` uma unica vez e que o mesmo veredito aparece em `details`, nos steps 1.5-1.7 e no Gate 1; LOW continua sem loop; hook `proactive_advisor` segue retornando resumo valido; pre-flight/wiring verdes.

