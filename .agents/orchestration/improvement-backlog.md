# Backlog Cont├¡nuo de Melhorias (`improvement-backlog.md`)

> **Reposit├│rio Persistente de Oportunidades de Evolu├º├úo do Framework**  
> *Governan├ºa estrita: Descoberta ÔåÆ Recomenda├º├úo ÔåÆ Salvamento com Aprova├º├úo do Usu├írio ÔåÆ Implementa├º├úo.*

---

## 1. Protocolo de Governan├ºa do Backlog

Este cat├ílogo preserva ideias e melhorias identificadas pelo **Corp-Pipeline Master Orchestrator**, garantindo que nenhuma oportunidade valiosa seja perdida ou implementada sem aprova├º├úo pr├®via.

### Estados do Ciclo de Vida:
- `PROPOSED`: Descoberta inicial pela intelig├¬ncia do orquestrador; aguardando aprecia├º├úo do usu├írio.
- `SAVED_NOT_APPROVED`: Usu├írio aprovou o salvamento para backlog, mas ainda n├úo autorizou a implementa├º├úo.
- `APPROVED`: Usu├írio autorizou formalmente o in├¡cio do desenvolvimento.
- `IN_PROGRESS`: Em desenvolvimento ativo seguindo o Corp-Pipeline (Fase 1 a 5).
- `IMPLEMENTED`: C├│digo implementado e pre-flight aprovado com testes verdes.
- `VERIFIED`: Validado formalmente em produ├º├úo ou mergeado no branch principal.
- `REJECTED`: Analisado e descartado com justificativa documentada.
- `DEFERRED`: Postergado para milestones futuras.
- `SUPERSEDED`: Substitu├¡do por uma proposta ou arquitetura mais moderna.

---

## 2. Tabela de Registro Geral de Melhorias

> ├ìndice aposentado em 2026-12-22 (`IMP-0094`): a tabela parou no `IMP-0054` e duplicava
> os status das se├º├Áes detalhadas (Se├º├úo 3), gerando drift de registro. Fonte ├║nica de
> verdade: as se├º├Áes `### ­ƒö╣ IMP-XXXX` abaixo, na ordem do ID.

---

## 3. Especifica├º├úo Detalhada das Propostas

---

### ­ƒö╣ IMP-0001: Detec├º├úo Autom├ítica do `.venv` no `stack_detector.py`
- **Categoria**: `AUTOMATION` | `RELIABILITY`
- **Status**: `VERIFIED`
- **Data de Descoberta**: 2026-11-19
- **Problema / Limita├º├úo Atual**: No Windows, se o desenvolvedor executa `pytest` ou `python` pelo terminal padr├úo sem o `.venv` ativado no path, o Python global pode n├úo conter as depend├¬ncias instaladas (`hypothesis`, `pytest-cov`, `pydantic`), causando falhas falsas. O `stack_detector.py` atualmente emite comandos gen├®ricos como `pytest` ao inv├®s de apontar para `.venv\Scripts\pytest` quando o `.venv` existe localmente.
- **Solu├º├úo Proposta**: Atualizar `stack_detector.py` para inspecionar se a pasta `.venv` existe no root. Em caso afirmativo no Windows, sugerir `.venv\Scripts\<tool>` ou `.venv/bin/<tool>` em sistemas Unix/macOS.
- **Benef├¡cios Esperados**: Execu├º├úo determin├¡stica dos testes e ferramentas de qualidade sem necessidade de ativa├º├úo manual do virtualenv.
- **Componentes Afetados**: `.agents/skills/corp-pipeline/scripts/stack_detector.py`.
- **Complexidade**: Baixa (10-15 linhas de c├│digo).
- **Riscos**: M├¡nimos.
- **Crit├®rios de Aceite**: `stack_detector.py` retorna caminhos do virtualenv quando detectado; testes unit├írios cobrem o comportamento.

---

### ­ƒö╣ IMP-0002: Circuit Breaker e Reconex├úo com Backoff no `RemoteMCPSSEClient`
- **Categoria**: `RELIABILITY` | `CAPABILITY`
- **Status**: `VERIFIED`
- **Data de Descoberta**: 2026-11-19
- **Problema / Limita├º├úo Atual**: O cliente SSE para MCP (`RemoteMCPSSEClient`) trata desconex├Áes imediatas, mas n├úo possui um padr├úo de circuit breaker integrado com retentativas autom├íticas e backoff exponencial quando o endpoint remoto fica intermitente.
- **Solu├º├úo Proposta**: Implementar padr├úo Circuit Breaker com tr├¬s estados (`CLOSED`, `OPEN`, `HALF_OPEN`) e pol├¡tica configur├ível de reconex├úo no cliente SSE.
- **Benef├¡cios Esperados**: Resili├¬ncia contra flutua├º├Áes de rede corporativa e prote├º├úo contra sobrecarga em endpoints MCP degradados.
- **Componentes Afetados**: `src/corporate_engineer/mcp/client.py`, `tests/test_mcp_client.py`.
- **Complexidade**: M├®dia (estimado: 60-80 linhas com PBT).
- **Riscos**: Complexidade de concorr├¬ncia em streaming.
- **Crit├®rios de Aceite**: Su├¡te de testes com simula├º├úo de timeout, transi├º├úo de estados do circuit breaker e 100% dos testes verdes.

---

### ­ƒö╣ IMP-0003: Script de Hook `SessionStart` com Inje├º├úo de Contexto Corp-Pipeline
- **Categoria**: `AUTOMATION` | `ARCHITECTURE`
- **Status**: `VERIFIED`
- **Data de Descoberta**: 2026-11-19
- **Problema / Limita├º├úo Atual**: Antigravity suporta `SessionStart` em `hooks.json`, mas atualmente n├úo havia nenhum hook configurado para alertar a sess├úo sobre o estado do projeto e o orquestrador Corp-Pipeline ativo.
- **Solu├º├úo Proposta**: Implementar `.agents/hooks.json` apontando para um script Python em `.agents/orchestration/hooks/session_start.py` que l├¬ o `state.md`, valida a sa├║de inicial e injeta a mensagem inicial no formato oficial protojson de Antigravity.
- **Benef├¡cios Esperados**: Inicializa├º├úo consistente e imediata em qualquer nova conversa sem interven├º├úo do usu├írio.
- **Componentes Afetados**: `.agents/hooks.json`, `.agents/orchestration/hooks/session_start.py`.
- **Complexidade**: Baixa.
- **Riscos**: Sa├¡da inv├ílida se o script emitir texto solto. Deve emitir exclusivamente JSON v├ílido no stdout.
- **Crit├®rios de Aceite**: Execu├º├úo do script com payload de entrada mockado produz JSON estritamente em conformidade com a especifica├º├úo de hooks do Antigravity.

---

### ­ƒö╣ IMP-0004: Cache de Indexa├º├úo AST Baseado em Hash SHA-256 de Conte├║do
- **Categoria**: `EFFICIENCY` | `PERFORMANCE`
- **Status**: `VERIFIED`
- **Data de Descoberta**: 2026-11-19
- **Problema / Limita├º├úo Atual**: O indexador AST (`ASTCodebaseIndexer`) re-analisa todos os arquivos `.py` a cada execu├º├úo de `corporate-engineer index`, mesmo quando os arquivos n├úo foram modificados.
- **Solu├º├úo Proposta**: Integrar o padr├úo `content-hash-cache-pattern`, armazenando os n├│s AST indexados indexados por SHA-256 do arquivo fonte em arquivo `.cache/ast_index.json`.
- **Benef├¡cios Esperados**: Redu├º├úo de at├® 90% no tempo de reindexa├º├úo em reposit├│rios grandes.
- **Componentes Afetados**: `src/corporate_engineer/rag/ast_indexer.py`.
- **Complexidade**: M├®dia.
- **Riscos**: Invalida├º├úo incorreta de cache em mudan├ºas de sintaxe.
- **Crit├®rios de Aceite**: Testes com Hypothesis garantem que o resultado com e sem cache ├® semanticamente id├¬ntico.

---

### ­ƒö╣ IMP-0005: Exporta├º├úo de Diagramas Mermaid Din├ómicos a partir da CLI `dag`
- **Categoria**: `CAPABILITY`
- **Status**: `VERIFIED`
- **Data de Descoberta**: 2026-11-19
- **Problema / Limita├º├úo Atual**: O comando `corporate-engineer dag` gera tabelas de texto ou JSON dos n├│s e transi├º├Áes, mas n├úo gera diagramas visuais leg├¡veis para documenta├º├úo ou PRs.
- **Solu├º├úo Proposta**: Adicionar flag `--mermaid` ao comando `dag` que produz uma string `flowchart TD` dos estados da FSM e depend├¬ncias de tarefas.
- **Benef├¡cios Esperados**: Visualiza├º├úo instant├ónea da topologia do grafo de engenharia e f├ícil inclus├úo em ADRs e relat├│rios.
- **Componentes Afetados**: `src/corporate_engineer/cli.py`, `src/corporate_engineer/orchestrator/graph.py`.
- **Complexidade**: Baixa.
- **Riscos**: M├¡nimos.
- **Crit├®rios de Aceite**: Flag `--mermaid` gera c├│digo Mermaid v├ílido testado via pytest.

---

### ­ƒö╣ IMP-0006: Motor Nativo de Mutation Testing via AST para Valida├º├úo de Testes AI
- **Categoria**: `QUALITY` | `RELIABILITY`
- **Status**: `VERIFIED`
- **Data de Descoberta**: 2026-11-20
- **Problema / Limita├º├úo Atual**: O pipeline avalia cobertura de c├│digo em linhas (`pytest-cov`), mas n├úo valida a assertividade real dos testes contra bugs l├│gicos. Testes gerados por IA correm o risco de passarem com 100% de cobertura mesmo quando h├í regress├Áes de l├│gica sutis.
- **Solu├º├úo Proposta**: Implementar motor nativo de Mutation Testing via manipula├º├úo de AST (`src/corporate_engineer/quality/mutation.py`), integrando mutadores de operadores relacionais, booleanos e retornos. Adicionar flag `--mutation` ao subcomando `corporate-engineer audit` para calcular e reportar o Mutation Score (% de mutantes mortos pela su├¡te de testes).
- **Benef├¡cios Esperados**: Certifica├º├úo objetiva de que a su├¡te de testes do reposit├│rio ├® robusta e resistente contra falhas l├│gicas e testes superficiais.
- **Componentes Afetados**: `src/corporate_engineer/quality/mutation.py`, `src/corporate_engineer/cli.py`, `tests/test_mutation.py`.
- **Complexidade**: M├®dia (M).
- **Riscos**: Tempo excessivo de execu├º├úo se mutantes n├úo forem testados de forma seletiva e isolada.
- **Crit├®rios de Aceite**: Motor gera mutantes sint├íticos v├ílidos, calcula taxa de mutantes mortos e sobrevive a auditoria pre-flight com 100% dos testes verdes.

---

### ­ƒö╣ IMP-0007: Evaluation-Driven Development (EDD) & Scorecard Sem├óntico
- **Categoria**: `GOVERNANCE` | `QUALITY`
- **Status**: `VERIFIED`
- **Data de Descoberta**: 2026-11-20
- **Problema / Limita├º├úo Atual**: N├úo h├í comando ou m├│dulo CLI para emitir um scorecard hol├¡stico da sa├║de do c├│digo (imutabilidade, tipagem Pydantic, complexidade ciclom├ítica, aus├¬ncia de code smells corporativos).
- **Solu├º├úo Proposta**: Criar o comando `corporate-engineer eval` e m├│dulo `src/corporate_engineer/eval/` que executa avalia├º├Áes sem├ónticas est├íticas e emite uma pontua├º├úo de 0 a 100 com scorecard em 5 eixos.
- **Benef├¡cios Esperados**: Observabilidade imediata da sa├║de da base de c├│digo contra degrada├º├úo por agentes aut├┤nomos.
- **Componentes Afetados**: `src/corporate_engineer/eval/`, `src/corporate_engineer/cli.py`.
- **Complexidade**: M├®dia (M).
- **Riscos**: Falsos positivos em regras heur├¡sticas de estilo se os limites n├úo forem calibrados.
- **Crit├®rios de Aceite**: Comando `eval` gera scorecard JSON/tabular detalhando conformidade com os 5 eixos.

---

### ­ƒö╣ IMP-0008: Code GraphRAG & An├ílise de Blast Radius / Impacto de Mudan├ºas
- **Categoria**: `EFFICIENCY` | `CAPABILITY`
- **Status**: `VERIFIED`
- **Data de Descoberta**: 2026-11-20
- **Problema / Limita├º├úo Atual**: O indexador AST atual mapeia classes e m├®todos por arquivo, mas n├úo calcula o grafo de impacto ("se a fun├º├úo X mudar, quais arquivos e testes s├úo diretamente afetados?").
- **Solu├º├úo Proposta**: Adicionar motor de c├ílculo de **Blast Radius / Impact Analysis** ao indexador AST e flag `index --impact-of <arquivo/fun├º├úo>`.
- **Benef├¡cios Esperados**: Permite que o pipeline execute cirurgicamente apenas os testes afetados por uma mudan├ºa, acelerando o ciclo TDD.
- **Componentes Afetados**: `src/corporate_engineer/rag/ast_indexer.py`, `src/corporate_engineer/cli.py`.
- **Complexidade**: M├®dia (M).
- **Riscos**: Chamadas din├ómicas (ex.: `getattr`) podem n├úo ser detectadas via AST est├ítico.
- **Crit├®rios de Aceite**: Identifica├º├úo precisa de s├¡mbolos dependentes com testes demonstrando acur├ícia no grafo.

---

### ­ƒö╣ IMP-0009: OpenTelemetry Agent Tracing & Span Telemetry (OTel LLMOps)
- **Categoria**: `OBSERVABILITY` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `PR-CORP-007.md`, `ADR-007`)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limita├º├úo Atual**: A execu├º├úo de DAGs, n├│s de agentes e ferramentas MCP n├úo gera traces de telemetria estruturados compat├¡veis com OpenTelemetry, dificultando a an├ílise de gargalos de lat├¬ncia, contagem de tokens consumidos e diagn├│stico de bugs distribu├¡dos.
- **Solu├º├úo Proposta**: Implementar m├│dulo `src/corporate_engineer/telemetry/` com `AgentTracer` gerando spans padronizados (`trace_id`, `span_id`, lat├¬ncia, contagem de tokens, prompt/completion payload, status de erro) e exportadores locais para JSON e coletores OTel.
- **Benef├¡cios Esperados**: Observabilidade de n├¡vel s├¬nior em produ├º├úo para mitigar o "observability gap" em sistemas multi-agentes.
- **Componentes Afetados**: `src/corporate_engineer/telemetry/`, `src/corporate_engineer/orchestrator/graph.py`, `src/corporate_engineer/mcp/client.py`.
- **Complexidade**: M├®dia (M).
- **Riscos**: Overhead de serializa├º├úo se n├úo for mantido ass├¡ncrono.
- **Crit├®rios de Aceite**: Spans gerados para cada n├│ do grafo com valida├º├úo de formato e testes unit├írios.

---

### ­ƒö╣ IMP-0010: Surgical TDD Runner Integrado ao Git Diff & Blast Radius
- **Categoria**: `EFFICIENCY` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `PR-CORP-008.md`, `ADR-008`)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limita├º├úo Atual**: O desenvolvedor ou agente precisa rodar `corporate-engineer blast-radius` manualmente e em seguida copiar o comando de teste para validar mudan├ºas no c├│digo.
- **Solu├º├úo Proposta**: Criar o subcomando `corporate-engineer test-surgical` que inspeciona o `git diff` contra a branch base (ex.: `main`), calcula automaticamente o blast radius dos s├¡mbolos/arquivos alterados e executa cirurgicamente apenas os testes afetados.
- **Benef├¡cios Esperados**: Redu├º├úo de at├® 80% no tempo de ciclo do loop TDD em reposit├│rios grandes.
- **Componentes Afetados**: `src/corporate_engineer/cli.py`, `src/corporate_engineer/rag/impact.py`.
- **Complexidade**: Baixa-M├®dia (S-M).
- **Riscos**: Mudan├ºas puramente din├ómicas podem exigir fallback para execu├º├úo completa da su├¡te.
- **Crit├®rios de Aceite**: `test-surgical` detecta altera├º├Áes locais n├úo commitadas ou no diff da branch e executa os testes afetados retornando c├│digo 0 ou 1.

---

### ­ƒö╣ IMP-0011: MCP Enterprise Hub & Tool Multiplexer (.mcp.json pools)
- **Categoria**: `INTEGRATION` | `CAPABILITY`
- **Status**: `VERIFIED` (Ref: `PR-CORP-011.md`, `ADR-011`)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limita├º├úo Atual**: O cliente MCP atual (`LocalMCPToolAdapter` e `RemoteMCPSSEClient`) gerencia um servidor isolado por vez via CLI ou par├ómetros pontuais. N├úo h├í suporte para carregar arquivos de configura├º├úo como `.mcp.json` e orquestrar m├║ltiplos servidores corporativos simultaneamente (ex.: GitHub, Jira, Postgres, Sentry).
- **Solu├º├úo Proposta**: Criar `MCPEnterpriseHub` que l├¬ arquivos `.mcp.json`, instancia pools de conex├Áes stdio/SSE com circuit breakers individuais e oferece um namespace unificado de ferramentas (`github.create_pr`, `postgres.query`, `jira.get_issue`).
- **Benef├¡cios Esperados**: Transforma o framework em uma plataforma unificada de consumo MCP enterprise.
- **Componentes Afetados**: `src/corporate_engineer/mcp/hub.py`, `src/corporate_engineer/cli.py`.
- **Complexidade**: M├®dia (M).
- **Riscos**: Gerenciamento de ciclo de vida de m├║ltiplos subprocessos em sistemas Windows.
- **Crit├®rios de Aceite**: Carregamento de configura├º├úo multi-servidor com resolu├º├úo de ferramentas e isolamento de falhas.

---

### ­ƒö╣ IMP-0012: AST Auto-Refactor & Self-Healing Fixer (Auto-Remedia├º├úo)
- **Categoria**: `AUTOMATION` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `PR-CORP-012.md`, `ADR-012`)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limita├º├úo Atual**: Quando os subcomandos `eval` (scorecard sem├óntico) ou `audit` detectam viola├º├Áes estruturais (ex.: m├®todos `__init__` sem `-> None`, aus├¬ncia de tipos em retornos evidentes, vari├íveis globais indevidas), a corre├º├úo necessita de interven├º├úo manual.
- **Solu├º├úo Proposta**: Adicionar o comando `corporate-engineer fix --auto` que utiliza `ast.NodeTransformer` para aplicar corre├º├Áes seguras e cir├║rgicas sem introduzir regress├Áes.
- **Benef├¡cios Esperados**: Aumento aut├┤nomo na pontua├º├úo do scorecard sem├óntico sem atrito manual.
- **Componentes Afetados**: `src/corporate_engineer/eval/fixer.py`, `src/corporate_engineer/cli.py`.
- **Complexidade**: M├®dia-Alta (M-L).
- **Riscos**: Risco de alterar sem├óntica do c├│digo se transforma├º├Áes n├úo forem estritamente conservadoras.
- **Crit├®rios de Aceite**: Transforma├º├Áes aplicadas s├úo validadas por re-execu├º├úo da su├¡te de testes existente.

---

### ­ƒö╣ IMP-0013: Open-Source System-One Decision Engine (Outlines / Local SLM)
- **Categoria**: `EFFICIENCY` | `ARCHITECTURE` | `PRIVACY`
- **Status**: `VERIFIED` (Ref: `PR-CORP-009.md`, `ADR-009`)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limita├º├úo Atual**: Decis├Áes categ├│ricas de alta frequ├¬ncia (como roteamento de subagentes na DAG, triagem de risco de mudan├ºas para o Surgical Runner e valida├º├úo sem├óntica de regras como imutabilidade) atualmente ou dependem de casamento heur├¡stico simples ou exigiriam invocar LLMs generativos pesados (System Two). Isso gera lat├¬ncia indesejada, alto custo de tokens, risco de parsing de JSON e depend├¬ncia de APIs propriet├írias fechadas (como Jev/TypeSafe AI).
- **Solu├º├úo Proposta**: Implementar um motor corporativo desacoplado de decis├Áes r├ípidas (System One) baseado em tecnologias open-source:
  1. *Constrained Logits Decoding*: via biblioteca `outlines` com SLMs locais leves (ex.: `Qwen/Qwen2.5-0.5B-Instruct` ou `SmolLM2-360M`) para sa├¡das Pydantic v2 estritas com 0% de erro de schema.
  2. *Calibra├º├úo Probabil├¡stica por NLI*: via modelos compactos de infer├¬ncia de linguagem natural (ex.: `ModernBERT` ou `DeBERTa-v3` via ONNX Runtime) para probabilidades cont├¡nuas (equivalente a `noul`/Yes-No).
  3. *Arquitetura Modular com Graceful Fallback*: fallback autom├ítico para `HeuristicDecisionEngine` se depend├¬ncias pesadas ou pesos locais n├úo estiverem instalados.
- **Benef├¡cios Esperados**: Despacho de subagentes e decis├Áes em sub-50ms no localhost, conformidade total de privacidade e dados corporativos (zero envio externo), 100% de precis├úo de schema e aus├¬ncia de custos de API.
- **Componentes Afetados**: `src/corporate_engineer/system_one/`, `src/corporate_engineer/orchestrator/`, `src/corporate_engineer/quality/`, `src/corporate_engineer/models.py`, `src/corporate_engineer/cli.py`.
- **Complexidade**: M├®dia (M).
- **Riscos**: Tamanho de depend├¬ncias e tempo de download inicial de modelos locais. Mitiga├º├úo: empacotamento opcional (`.[system-one]`), lazy-loading e fallback heur├¡stico nativo.
- **Crit├®rios de Aceite**: Contratos Pydantic v2 para `DecisionChoice`, `DecisionScore` e `DecisionNoul`; interface abstrata `SystemOneEngine` com implementa├º├úo concreta e fallback est├ítico; su├¡te de testes com 100% de isolamento e zero chamadas de rede externas.

---

### ­ƒö╣ IMP-0014: Free System-One SLM Fine-Tuning Pipeline & Universal Framework Injection
- **Categoria**: `EFFICIENCY` | `ARCHITECTURE` | `AI-ENGINEERING`
- **Status**: `VERIFIED` (Ref: `PR-CORP-010.md`, `ADR-010`)
- **Data de Descoberta**: 2026-11-20
- **Problema / Limita├º├úo Atual**: O motor `SystemOne` introduzido em `IMP-0013` provou o valor de decis├Áes reflexivas ultrarr├ípidas, mas opera apenas em um subconjunto de pontos de decis├úo (roteamento de agente e risco geral de diff). Al├®m disso, n├úo existia um pipeline padronizado, reprodut├¡vel e 100% gratuito para sintetizar datasets de dom├¡nio do framework e treinar/otimizar SLMs compactos (0.5B / 360M) via LoRA/PEFT e exportar para ONNX Int8.
- **Solu├º├úo Proposta**:
  1. *Gerador de Dataset Sint├®tico Corporativo (`system_one/dataset.py`)*: Extrai e sintetiza amostras tipadas Pydantic v2 cobrindo roteamento de subagentes, avalia├º├úo de risco de diffs, sele├º├úo de commit types e descarte de n├│s da DAG, exportando para formato compat├¡vel com Hugging Face / SFTTrainer.
  2. *Pipeline de Fine-Tuning & Exporta├º├úo Gratuita (`system_one/trainer.py` e recipe Colab/local)*: Harness de treinamento baseado em LoRA/PEFT projetado para execu├º├úo a custo zero no Google Colab T4 / Kaggle / CPU local com exporta├º├úo para ONNX Runtime Int8.
  3. *Inje├º├úo Universal do System One*: Plugar o motor System One em:
     - `orchestrator/graph.py`: Pular n├│s dinamicamente (`should_skip_node`) e triagem de falhas (`triage_node_failure`).
     - `quality/surgical_runner.py`: Avalia├º├úo de expans├úo do escopo de testes para integra├º├úo (`evaluate_scope_expansion`).
     - `git_utils.py`: Classifica├º├úo autom├ítica de tipo de commit convencional a partir do diff (`classify_commit_type`).
     - `rag/impact.py`: Filtro e poda de contexto para redu├º├úo de tokens do Sistema 2 (`prune_context`).
  4. *CLI Corporativa*: Extens├úo do subcomando `corporate-engineer decide` e novo subcomando `corporate-engineer dataset`.
- **Benef├¡cios Esperados**: Redu├º├úo de mais de 70% no consumo de tokens do Sistema 2, decis├Áes determin├¡sticas em sub-5ms em todo o ciclo de engenharia e autonomia cognitiva local a custo financeiro zero.
- **Componentes Afetados**: `src/corporate_engineer/system_one/`, `src/corporate_engineer/orchestrator/`, `src/corporate_engineer/quality/`, `src/corporate_engineer/rag/`, `src/corporate_engineer/git_utils.py`, `src/corporate_engineer/models.py`, `src/corporate_engineer/cli.py`.
- **Complexidade**: M├®dia (M).
- **Riscos**: Depend├¬ncias opcionais pesadas no ambiente corporativo padr├úo. Mitiga├º├úo: arquitetura pura desacoplada, fallback heur├¡stico nativo e receitas standalone para Colab.
- **Crit├®rios de Aceite**: Modelos Pydantic v2 tipados (`TrainingSample`, `DatasetReport`), gerador de dataset funcional com exporta├º├úo JSONL, m├®todos de integra├º├úo nos m├│dulos do framework, receita de fine-tuning gratuita e 100% dos testes passando com 0 erros de linter e tipagem.

---

### ­ƒö╣ IMP-0015: Autonomous Benchmark & Eval Harness (Heuristic vs Outlines vs ONNX)
- **Categoria**: `QUALITY` | `EFFICIENCY` | `OBSERVABILITY`
- **Status**: `VERIFIED` (Ref: `PR-CORP-015.md`, `ADR-015`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limita├º├úo Atual**: Com tr├¬s motores de decis├úo dispon├¡veis no framework (`HeuristicDecisionEngine`, `OutlinesDecisionEngine` e `ONNXNLIDecisionEngine`), n├úo existe um comando ou m├│dulo padronizado de benchmark que compare quantitativamente e empiricamente a acur├ícia, lat├¬ncia (P50/P95/P99), throughput (RPS) e consumo de recursos entre eles no dataset de dom├¡nio.
- **Solu├º├úo Proposta**:
  1. *Modelos DTO Pydantic v2 (`models.py`)*: `EngineLatencyStats`, `EngineBenchmarkResult`, `BenchmarkReport` com valida├º├úo estrita.
  2. *Motor de Benchmark (`system_one/benchmark.py`)*: `SystemOneBenchmark` que executa baterias de testes em lote e isolados com temporiza├º├úo de alta precis├úo (`time.perf_counter`), c├ílculo estat├¡stico de percentis e avalia├º├úo de acur├ícia contra outputs esperados.
  3. *CLI Corporativa (`cli.py`)*: Subcomando `corporate-engineer benchmark` suportando `--dataset`, `--engines`, `--iterations`, `--max-samples`, `--format [text|json|markdown]` e `--output`.
  4. *Recomenda├º├Áes Autom├íticas*: Gera├º├úo de scorecard comparativo destacando o motor vencedor em lat├¬ncia e acur├ícia.
- **Benef├¡cios Esperados**: Evid├¬ncias cient├¡ficas e reprodut├¡veis para guiar decis├Áes de roteamento e dimensionamento de infraestrutura em produ├º├úo.
- **Componentes Afetados**: `src/corporate_engineer/models.py`, `src/corporate_engineer/system_one/benchmark.py`, `src/corporate_engineer/cli.py`, `tests/test_system_one_benchmark.py`.
- **Complexidade**: M├®dia (M).
- **Riscos**: Varia├º├úo de lat├¬ncia em ambientes sem GPU ou com carga concorrente de CPU. Mitiga├º├úo: fases de aquecimento (*warmup*) e m├║ltiplas itera├º├Áes com percentis P50/P95.
- **Crit├®rios de Aceite**: M├│dulo de benchmark funcional, subcomando CLI registrado, relat├│rios text/json/markdown v├ílidos, 100% dos testes unit├írios passando e aprova├º├úo no Pre-Flight.

---

### ­ƒö╣ IMP-0016: Multi-Agent Swarm Coordinator via MCP Hub
- **Categoria**: `ORCHESTRATION` | `INTEGRATION` | `CAPABILITY`
- **Status**: `VERIFIED` (Ref: `PR-CORP-016.md`, `ADR-016`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limita├º├úo Atual**: O framework disp├Áe de um cat├ílogo can├┤nico de 8 subagentes (`architect`, `tdd-guide`, `code-reviewer`, `python-reviewer`, `security-reviewer`, etc.) e do `MCPEnterpriseHub` (IMP-0011) com circuit breakers e poda sem├óntica. No entanto, a execu├º├úo multi-agente ainda ocorre de modo sequencial ou em tarefas isoladas na DAG. N├úo h├í um **Swarm Coordinator** nativo que despache sub-tarefas especializadas em paralelo (Fan-Out/Fan-In), injete dinamicamente apenas o subset de ferramentas MCP apropriado para cada subagente com circuit breaker individual, e agregue pareceres para forma├º├úo de consenso (ex.: revis├úo tripartite entre arquitetura, seguran├ºa e c├│digo).
- **Solu├º├úo Proposta**:
  1. *Modelos DTO Pydantic v2 (`models.py`)*: `SwarmMember`, `SwarmTaskResult`, `SwarmGoalReport`.
  2. *Motor Swarm Coordinator (`orchestrator/swarm.py`)*:
     - `SwarmCoordinator` integrado ao `MCPEnterpriseHub` e ao `SystemOneRouter`.
     - Despacho paralelo concorrente (ThreadPool/Async) com barreira de sincroniza├º├úo (*join*) e agrega├º├úo de consenso.
     - Poda seletiva de ferramentas MCP por papel do subagente (`prune_tools_for_prompt`).
     - Isolamento de falhas por Circuit Breaker individual por ferramenta/servidor.
  3. *CLI Corporativa (`cli.py`)*: Subcomando `corporate-engineer swarm` com modos `run` (Fan-Out/Fan-In para metas distribu├¡das) e `consensus` (revis├úo multi-agente concorrente com vota├º├úo).
- **Benef├¡cios Esperados**: Execu├º├úo distribu├¡da de alta velocidade para tarefas complexas de engenharia, redu├º├úo de gargalos sequenciais e governan├ºa coletiva multi-perspectiva com ferramentas seguras.
- **Componentes Afetados**: `src/corporate_engineer/models.py`, `src/corporate_engineer/orchestrator/swarm.py`, `src/corporate_engineer/cli.py`, `tests/test_swarm_coordinator.py`.
- **Complexidade**: M├®dia-Alta (M-L).
- **Riscos**: Concorr├¬ncia de subprocessos stdio de ferramentas MCP no Windows. Mitiga├º├úo: isolamento por membro do swarm e fallback seguro com circuit breaker.
- **Crit├®rios de Aceite**: `SwarmCoordinator` despacha tarefas concorrentes, injeta ferramentas MCP com circuit breaker, agrega consenso e atinge 100% de testes passando e aprova├º├úo no Pre-Flight.

---

### ­ƒö╣ IMP-0018: Context-Aware Metaprompt Engine & Prompt Refiner
- **Categoria**: `INTELLIGENCE` | `ORCHESTRATION` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-018`, `PR-CORP-018.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limita├º├úo Atual**: O pipeline do framework depende da qualidade e clareza do prompt inicial do usu├írio. Prompts informais ou sucintos (ex.: "adicione timeout no mcp") levam a desvios de escopo, ambiguidades nos testes TDD e sobrecarga na fase de perguntas investigativas do `/grill-me_v2`. N├úo havia uma camada formal de pr├®-processamento para transformar o input humano em um metaprompt t├®cnico ancorado no contexto real do reposit├│rio (AST, dom├¡nios e contratos).
- **Solu├º├úo Proposta**:
  1. *Modelos DTO Pydantic v2 (`models.py`)*: `RevisedPromptSpec` com requisitos funcionais, n├úo-funcionais corporativos, m├│dulos afetados, restri├º├Áes out-of-scope, cen├írios TDD e score de confian├ºa.
  2. *Motor Context-Aware Refiner (`prompt/refiner.py`)*:
     - Detec├º├úo l├®xica de dom├¡nios corporativos (`mcp`, `orchestrator`, `quality`, `rag`, `system_one`, `cli`).
     - Fast-Path Bypass determin├¡stico para comandos operacionais (`pytest`, `git status`, `/preflight`).
     - S├¡ntese de metaprompt t├®cnico em Markdown para alimentar o orquestrador e subagentes.
  3. *CLI Corporativa (`cli.py`)*: Subcomando `corporate-engineer prompt refine <prompt>` com flags `--bypass-gate`, `--format [text|json|markdown]`, `--workspace` e `--output`.
- **Benef├¡cios Esperados**: Redu├º├úo de ambiguidades na entrada do pipeline, delimita├º├úo precisa de escopo, gera├º├úo antecipada de casos de teste TDD e transpar├¬ncia via preview de refinamento.
- **Componentes Afetados**: `src/corporate_engineer/models.py`, `src/corporate_engineer/prompt/`, `src/corporate_engineer/cli.py`, `tests/test_metaprompt_engine.py`.
- **Complexidade**: M├®dia (M).
- **Riscos**: Reescritas desnecess├írias em comandos simples. Mitiga├º├úo: Fast-Path Bypass autom├ítico para comandos operacionais e queries curtas.
- **Crit├®rios de Aceite**: `ContextAwarePromptRefiner` funcional com suporte a bypass e enriquecimento, subcomando CLI registrado, 100% dos testes unit├írios passando e aprova├º├úo no Pre-Flight.

---

### ­ƒö╣ IMP-0017: GitHub Actions Workflow de Auto-Remedia├º├úo em PRs (`self-heal.yml`)
- **Categoria**: `AUTOMATION` | `QUALITY` | `CI/CD`
- **Status**: `VERIFIED` (Ref: `ADR-017`, `PR-CORP-017.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limita├º├úo Atual**: O framework disp├Áe do motor `ASTSelfHealingFixer` (`src/corporate_engineer/eval/fixer.py`) e do subcomando `corporate-engineer fix --auto`, capazes de corrigir automaticamente viola├º├Áes estruturais comuns (`__init__ -> None`, mutabilidade em defaults, limpeza de declara├º├Áes `pass` redundantes). Contudo, essa capacidade s├│ ├® executada se o desenvolvedor rodar o comando localmente. Em Pull Requests abertos no GitHub, essas falhas podem quebrar o CI ou degradar a qualidade do c├│digo caso passem desapercebidas.
- **Solu├º├úo Proposta**:
  1. *Workflow de CI (`.github/workflows/self-heal.yml`)*: Acionado em eventos `pull_request` (`opened`, `synchronize`, `reopened`).
  2. *Etapas de Execu├º├úo*:
     - Checkout do reposit├│rio no branch do PR (`ref: ${{ github.head_ref }}`).
     - Setup do ambiente Python e instala├º├úo de depend├¬ncias m├¡nimas.
     - Execu├º├úo de `corporate-engineer fix --auto --path src/`.
     - Verifica├º├úo de diffs locais via `git status --porcelain`.
     - Se houver altera├º├Áes aplicadas, commit e push autom├íticos no branch do PR (`chore(self-heal): apply automated AST fixes`).
     - Execu├º├úo da auditoria de qualidade `corporate-engineer audit --strict` com verifica├º├úo estrita.
  3. *Script / M├│dulo Auxiliar & Testes*: Testes automatizados em `tests/test_self_heal_workflow.py` validando sintaxe YAML do workflow, conformidade de seguran├ºa e integra├º├úo com a su├¡te de testes.
- **Benef├¡cios Esperados**: Manuten├º├úo cont├¡nua e aut├┤noma da qualidade da base de c├│digo sem exigir esfor├ºo manual de revis├úo em detalhes sint├íticos triviais.
- **Componentes Afetados**: `.github/workflows/self-heal.yml`, `tests/test_self_heal_workflow.py`.
- **Complexidade**: Baixa-M├®dia (S-M).
- **Riscos**: Loops de trigger caso o commit do bot dispare o workflow novamente. Mitiga├º├úo: usar `[skip ci]` ou token padr├úo `GITHUB_TOKEN` que por padr├úo n├úo re-dispara workflows.
- **Crit├®rios de Aceite**: Workflow `.github/workflows/self-heal.yml` sintaticamente v├ílido, testado via suite automatizada, com mitiga├º├úo de loops e aprova├º├úo no Pre-Flight.

---

### ­ƒö╣ IMP-0019: Autonomous End-to-End Engineering Runner & Dogfooding Pipeline (`cli run`)
- **Categoria**: `ORCHESTRATION` | `CAPABILITY` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-019`, `PR-CORP-019.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limita├º├úo Atual**: O framework disp├Áe da m├íquina de estados finitos (`AutonomousEngineeringGraph`), motor de refinamento contextual (`ContextAwarePromptRefiner`), auto-remedia├º├úo de AST (`ASTSelfHealingFixer`), port├úo de qualidade (`QualityGateRunner`) e telemetria OpenTelemetry. Contudo, o subcomando `corporate-engineer run` apenas inicializava o grafo e imprimia o estado inicial, sem conduzir a execu├º├úo aut├┤noma completa das 5 fases de engenharia (`PLANNING` -> `TDD` -> `IMPLEMENT` -> `AUDIT` -> `DELIVER`), sem salvar checkpoints em cada transi├º├úo e sem gerar relat├│rio consolidado de entrega (`RunExecutionReport`).
- **Solu├º├úo Proposta**:
  1. *Modelos DTO Pydantic v2 (`models.py`)*: `RunExecutionReport` com status, fase final, itera├º├Áes, checkpoints gerados, plano refinado, arquivos de teste, contagem de altera├º├Áes, status de auditoria, dura├º├úo e suporte a `--dry-run`.
  2. *Motor de Execu├º├úo de Ciclo de Vida Completo (`orchestrator/graph.py`)*:
     - M├®todo `run_pipeline(dry_run=False, auto_deliver=True, strict_audit=True) -> RunExecutionReport`.
     - Fase `PLANNING`: refinamento contextual com ancoragem sem├óntica via `ContextAwarePromptRefiner`, avan├ºo de fase e checkpoint.
     - Fase `TDD`: identifica├º├úo/execu├º├úo cir├║rgica de cen├írios de teste, avan├ºo de fase e checkpoint.
     - Fase `IMPLEMENT`: execu├º├úo de auto-remedia├º├úo de AST ou registro de diffs, avan├ºo de fase e checkpoint.
     - Fase `AUDIT`: execu├º├úo de secret scan e verifica├º├úo estrita via `QualityGateRunner`. Se aprovado, transi├º├úo para `DELIVER`; se reprovado, transi├º├úo e triagem de falhas.
     - Fase `DELIVER`: fechamento com spans de rastreamento OpenTelemetry e exporta├º├úo do relat├│rio.
  3. *CLI Corporativa (`cli.py`)*: Subcomando `corporate-engineer run` atualizado com suporte a `--dry-run`, `--strict-audit`, `--format [text|json|markdown]` e `--output`.
- **Benef├¡cios Esperados**: Capacidade real de dogfooding end-to-end do framework em reposit├│rios corporativos, rastreabilidade determin├¡stica por checkpoints e relat├│rios executivos estruturados.
- **Componentes Afetados**: `src/corporate_engineer/models.py`, `src/corporate_engineer/orchestrator/graph.py`, `src/corporate_engineer/cli.py`, `tests/test_autonomous_runner.py`.
- **Complexidade**: M├®dia (M).
- **Riscos**: Execu├º├úo indevida de altera├º├Áes no c├│digo em modo dogfooding. Mitiga├º├úo: flag `--dry-run` para simula├º├úo segura e idempotente sem muta├º├Áes de arquivos de c├│digo.
- **Crit├®rios de Aceite**: Su├¡te de testes automatizados com cobertura do ciclo completo, suporte a `--dry-run`, gera├º├úo de checkpoints v├ílidos, aprova├º├úo no Pre-Flight e relat├│rio de execu├º├úo emitido com sucesso.

---

### ­ƒö╣ IMP-0020: Blindagem de Concorr├¬ncia & Thread-Safety no Swarm e Tracer (RLock & ContextVars)
- **Categoria**: `RELIABILITY` | `OBSERVABILITY` | `ORCHESTRATION`
- **Status**: `VERIFIED` (Ref: `ADR-021`, `PR-CORP-020.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limita├º├úo Atual**:
  1. No `SwarmCoordinator` (`src/corporate_engineer/orchestrator/swarm.py:93-119`), o status dos membros (`member.status = "WORKING" / "COMPLETED"`) ├® mutado concorrentemente em threads do `ThreadPoolExecutor` sem controle de concorr├¬ncia ou sincroniza├º├úo, gerando potenciais *race conditions*.
  2. No `AgentTracer` (`src/corporate_engineer/telemetry/tracer.py:42-43`), a pilha de spans ativos `_active_stack` e a lista `spans` n├úo s├úo thread-safe. Quando m├║ltiplos n├│s paralelos no DAG ou tarefas concorrentes compartilham o mesmo tracer, a manipula├º├úo de spans pode colidir. Al├®m disso, em `export_trace` (L131-L141), se um span possuir tanto `tokens` quanto `gen_ai.usage.total_tokens`, os tokens s├úo somados em duplicidade.
  3. No `CircuitBreaker` (`src/corporate_engineer/mcp/circuit_breaker.py:48-55`), as transi├º├Áes de estado (`OPEN`, `HALF_OPEN`) n├úo possuem locks de thread.
- **Solu├º├úo Proposta**:
  1. *Swarm Imut├ível*: Tratar `SwarmMember` como DTO Pydantic imut├ível (`member.model_copy(update={"status": ...})`) e proteger acessos ao hub com `threading.Lock`.
  2. *Tracer Context-Aware*: Proteger manipuladores de spans com `threading.RLock()` ou `contextvars.ContextVar` para pilhas isoladas por contexto/thread. Corrigir c├ílculo de m├®tricas em `export_trace` com ordem de preced├¬ncia expl├¡cita (`gen_ai.usage.total_tokens` priorit├írio com break).
  3. *Circuit Breaker*: Adicionar `threading.RLock()` para proteger `record_success`, `record_failure`, `can_execute` e `state`.
- **Benef├¡cios Esperados**: Execu├º├úo concorrente 100% thread-safe sem corrup├º├úo de estado interno, isolamento real entre threads no Swarm/DAG e m├®tricas precisas de consumo de tokens OTel.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/swarm.py`, `src/corporate_engineer/telemetry/tracer.py`, `src/corporate_engineer/mcp/circuit_breaker.py`, `tests/test_swarm_coordinator.py`, `tests/test_tracer.py`.
- **Complexidade**: M├®dia (M).
- **Riscos**: M├¡nimos, desde que os locks sejam reentrantes (`RLock`) evitando deadlocks.
- **Crit├®rios de Aceite**: Testes com concorr├¬ncia paralela sob carga passando sem race conditions e verifica├º├úo estrita de contagem ├║nica de tokens no tracer.

---

### ­ƒö╣ IMP-0021: Isolamento At├┤mico do Motor de Testes de Muta├º├úo (Safe Sandbox & Atomic Reversion)
- **Categoria**: `QUALITY` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-022`, `PR-CORP-021.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limita├º├úo Atual**: O motor `MutationTestingEngine` (`src/corporate_engineer/quality/mutation.py:198-257`) sobrescreve diretamente os arquivos de c├│digo-fonte no disco (`target_path.write_text(mutated_code)`). Caso o processo seja interrompido abruptamente (SIGINT/Ctrl+C, timeout, queda de energia ou crash do pytest), o c├│digo de produ├º├úo permanece mutado/corrompido no disco sem revers├úo autom├ítica.
- **Solu├º├úo Proposta**:
  1. Implementar mecanismo de sandbox at├┤mico via `tempfile.TemporaryDirectory` ou context manager com garantia de backup (`.bak`) e revers├úo at├┤mica em bloco `try/finally`.
  2. Registrar e capturar sinais de SO (`signal.SIGINT`, `signal.SIGTERM`) durante a execu├º├úo de muta├º├Áes para garantir revers├úo imediata antes do encerramento do processo.
  3. No `_SingleNodeMutator`, evitar dessincroniza├º├úo de contagem de n├│s em geradores/comprehensions e capturar erros de sintaxe com logging expl├¡cito em vez de engolir exce├º├Áes.
- **Benef├¡cios Esperados**: Blindagem contra corrup├º├úo acidental do reposit├│rio durante testes de muta├º├úo e maior confiabilidade no c├ílculo do Mutation Score.
- **Componentes Afetados**: `src/corporate_engineer/quality/mutation.py`, `tests/test_mutation_testing.py`.
- **Complexidade**: M├®dia (M).
- **Riscos**: Overhead de I/O em disco ao criar c├│pias tempor├írias. Mitiga├º├úo: usar c├│pia at├┤mica em mem├│ria ou backup localizado pontual.
- **Crit├®rios de Aceite**: Simula├º├úo de interrup├º├úo abrupta comprova revers├úo 100% confi├ível do c├│digo original.

---

### ­ƒö╣ IMP-0022: Tratamento Robusto de Timeouts Git e Elimina├º├úo de Erros Silenciosos no Pre-Flight
- **Categoria**: `RELIABILITY` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-024`, `PR-CORP-022.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limita├º├úo Atual**:
  1. Em `src/corporate_engineer/git_utils.py:107, 122, 157`, comandos como `git ls-remote` e `git push` usam timeouts agressivos de 2s-3s e capturam genericamente `(OSError, subprocess.SubprocessError): return False`. Em caso de lat├¬ncia de rede, VPN ou autentica├º├úo pendente, a falha ├® mascarada como "branch n├úo existe" ou "push falhou sem motivo".
  2. Em `src/corporate_engineer/quality/surgical_runner.py:48, 71`, comandos `git status` e `git diff` falham silenciosamente com `pass` em caso de erro, gerando lista vazia de arquivos e abortando testes cir├║rgicos sem aviso.
  3. Em `src/corporate_engineer/quality/gate.py:65-73`, `subprocess.run(actual_cmd, shell=True)` usa interpola├º├úo de string e timeout hardcoded de 120s.
- **Solu├º├úo Proposta**:
  1. Capturar explicitamente `subprocess.TimeoutExpired` em `git_utils.py`, emitindo logs com `logger.warning` / `logger.error` e mensagens de erro estruturadas.
  2. Permitir configura├º├úo de timeout ajust├ível para opera├º├Áes remotas (ex: 15s padr├úo).
  3. No `surgical_runner.py`, emitir aviso ou erro claro quando `git status`/`diff` falhar (ex: `.git/index.lock` presente).
  4. No `gate.py`, migrar para `shell=False` com lista de argumentos e timeout configur├ível.
- **Benef├¡cios Esperados**: Diagn├│sticos transparentes de conectividade Git, elimina├º├úo de falsos negativos no pipeline e redu├º├úo de risco de seguran├ºa por shell injection.
- **Componentes Afetados**: `src/corporate_engineer/git_utils.py`, `src/corporate_engineer/quality/surgical_runner.py`, `src/corporate_engineer/quality/gate.py`.
- **Complexidade**: Baixa-M├®dia (S-M).
- **Riscos**: M├¡nimos.
- **Crit├®rios de Aceite**: Falhas de timeout no git geram logs descritivos; `gate.py` executa via `shell=False`.

---

### ­ƒö╣ IMP-0023: Modulariza├º├úo da CLI Corporativa (Decomposi├º├úo do Mon├│lito de 1661 Linhas)
- **Categoria**: `MAINTAINABILITY` | `ARCHITECTURE`
- **Status**: `VERIFIED` (Ref: `ADR-026`, `PR-CORP-023.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limita├º├úo Atual**: O arquivo `src/corporate_engineer/cli.py` atingiu 1661 linhas, concentrando o parsing de argumentos, formata├º├úo de sa├¡da e execu├º├úo l├│gica de mais de 15 subcomandos (`audit`, `index`, `dag`, `mcp`, `eval`, `blast-radius`, `telemetry`, `test-surgical`, `decide`, `dataset`, `fix`, `clean`, `benchmark`, `swarm`, `prompt`, `run`). Isso viola as regras de design corporativo (limite suave de 800 linhas por arquivo), dificulta revis├Áes de c├│digo e obriga o uso de imports tardios espalhados pelo arquivo.
- **Solu├º├úo Proposta**:
  1. Criar o subpacote `src/corporate_engineer/cli/commands/`:
     - `cmd_audit.py`, `cmd_index.py`, `cmd_dag.py`, `cmd_mcp.py`, `cmd_swarm.py`, `cmd_run.py`, etc.
  2. Manter em `src/corporate_engineer/cli.py` (ou `cli/main.py`) apenas o parser central, configura├º├úo de subparsers e despacho limpo.
  3. Assegurar compatibilidade retroativa total de todos os subcomandos e argumentos existentes.
- **Benef├¡cios Esperados**: Redu├º├úo do tamanho do arquivo principal para <200 linhas, alta coes├úo e baixo acoplamento por subcomando, facilidade para adi├º├úo de novos comandos sem risco de merge conflicts.
- **Componentes Afetados**: `src/corporate_engineer/cli.py`, `src/corporate_engineer/cli/commands/`, `tests/test_cli.py`.
- **Complexidade**: M├®dia-Alta (M-L).
- **Riscos**: Quebra inadvertida de algum subcomando ou flag. Mitiga├º├úo: su├¡te abrangente de testes CLI existentes (`tests/test_cli.py`) executada como gate antes e depois da refatora├º├úo.
- **Crit├®rios de Aceite**: CLI decomposta em m├│dulos dedicados, 100% dos testes CLI verdes sem quebra de interface e `cli.py` reduzido para <250 linhas.

---

### ­ƒö╣ IMP-0024: Gemini LoRA Modular Pipeline para Motion Graphics & Tool Calling (DarkFactory)
- **Categoria**: `CAPABILITY` | `INTELLIGENCE` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-020`, `PR-CORP-020.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limita├º├úo Atual**: O projeto DarkFactory necessitava de modelos capazes de gerar motion graphics de alta fidelidade visual (Remotion, Manim, Blender Python) e chamadas de ferramentas determin├¡sticas para orquestra├º├úo. O Gemini 3.8 Flash zero-shot gen├®rico apresentava falhas espor├ídicas de sintaxe e interpola├º├úo. Faltava no framework um pipeline de dados especializado em preparar, validar e exportar datasets de fine-tuning (LoRA/PEFT) no formato can├┤nico da Vertex AI.
- **Solu├º├úo Proposta**:
  1. *Modelos DTO Pydantic v2 (`src/corporate_engineer/models.py`)*:
     - `LoraDomain`: `MOTION_REMOTION`, `MOTION_MANIM`, `MOTION_BLENDER`, `TOOL_CALLING`.
     - `LoraTrainingSample`, `LoraDatasetConfig`, `LoraValidationReport`, `LoraExportResult`.
  2. *Gerador de Datasets Sint├®ticos (`src/corporate_engineer/lora/generator.py`)*:
     - Gera├º├úo de templates com est├®tica cyber-industrial da DarkFactory, curvas de mola (*spring mechanics*), interpola├º├Áes e schemas JSON multi-turn.
  3. *Validador de Sintaxe & AST (`src/corporate_engineer/lora/validator.py`)*:
     - `ast.parse` para Python (Manim e Blender `bpy`), valida├º├úo estrutural de TSX/JSX para Remotion e valida├º├úo estrita de JSON Schema para Tool Calling.
  4. *Formatador e Exportador Vertex AI (`src/corporate_engineer/lora/exporter.py`)*:
     - Exporta├º├úo em JSONL no padr├úo Google Cloud Vertex AI / AI Studio SFT com Zero-Secret Guard integrado (`[REDACTED_SECRET]`), particionamento determin├¡stico 80/20 train/validation e estimativa de tokens.
  5. *CLI Corporativa (`src/corporate_engineer/cli.py`)*:
     - Subcomando `corporate-engineer lora` com a├º├Áes `generate`, `validate` e `export`.
- **Benef├¡cios Esperados**: Viabilidade real de especializa├º├úo modular de LLMs leves (Gemini Flash) para gera├º├úo de c├│digo de motion no n├¡vel de modelos de fronteira e orquestra├º├úo de ferramentas 100% determin├¡stica.
- **Componentes Afetados**: `src/corporate_engineer/models.py`, `src/corporate_engineer/lora/`, `src/corporate_engineer/cli.py`, `tests/test_gemini_lora_pipeline.py`.
- **Complexidade**: M├®dia-Alta (M-L).
- **Crit├®rios de Aceite**: 29 testes unit├írios passando em `tests/test_gemini_lora_pipeline.py`, 0 erros Ruff/Mypy, Zero-Secret Guard ativo e CLI funcional.

---

### ­ƒö╣ IMP-0025: Autonomous Proactive Intelligence & Full E2E Lifecycle Hook Suite
- **Categoria**: `ORCHESTRATION` | `INTELLIGENCE` | `AUTOMATION` | `TRANSCENDENCE`
- **Status**: `VERIFIED` (Ref: `ADR-023`, [PR-CORP-080](docs/pull_requests/PR-CORP-080.md), [PR #104](https://github.com/jonatanciamarro/corporate-engineer/pull/104) / merge `c01bd4b`, branch `chore/IMP-0077-onnx-artifact-cleanup`; evid├¬ncia 2026-12-12: 5 hooks mapeados em `.agents/hooks.json`, scripts presentes, git hooks `pre-commit`/`pre-push` instalados, 60 testes de hooks/adapters/wiring PASS, `audit --wiring --strict` PASS)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limita├º├úo Atual**: O projeto desenvolveu dezenas de componentes aut├┤nomos (prompt refiner, System 1 router, AST self-healing fixer, blast radius calculator, OTel tracer, safe storage cleaner, git link generator), mas muitos operavam sob demanda via CLI manual. Faltava integr├í-los de forma 100% autom├ítica e cont├¡nua nos eventos de ciclo de vida do Antigravity (`SessionStart`, `PreInvocation`, `PreToolUse`, `PostToolUse`, `Stop`) e no Git local (`pre-commit`, `pre-push`), mantendo o orquestrador sempre 2 passos ├á frente.
- **Solu├º├úo Proposta**:
  1. *Modelos DTO Pydantic v2 (`src/corporate_engineer/models.py`)*:
     - `AnticipationStep`, `AnticipationPlan`.
  2. *Motor de Antecipa├º├úo Proativa (`src/corporate_engineer/orchestrator/anticipator.py`)*:
     - `ProactiveAnticipator`: integra `ContextAwarePromptRefiner` e `SystemOneRouter`, formula passo +1 (imediato) e passo +2 (subsequente) e gera relat├│rios de orienta├º├úo em tempo real.
  3. *Su├¡te de Hooks do Ciclo de Vida (`.agents/orchestration/hooks/`)*:
     - `session_start.py` (diagn├│stico de sa├║de, disco via `SafeStorageCleaner`, branch e living state).
     - `proactive_advisor.py` (PreInvocation: intelig├¬ncia 2 passos ├á frente e link PR 1-clique).
     - `pre_tool_security_guard.py` (PreToolUse: Zero-Secret Guard em `write_file|edit_file`).
     - `post_tool_auto_healer.py` (PostToolUse: AST self-healing fixer, ruff format e c├ílculo de blast radius).
     - `session_turnover_gate.py` (Stop: port├úo de integridade de `state.md`).
  4. *Ativa├º├úo em `.agents/hooks.json`*:
     - Mapeamento oficial dos 5 hooks com isolamento e timeouts seguros.
  5. *Git Hooks Locais (`scripts/install_git_hooks.py`)*:
     - Instala├º├úo de hooks `pre-commit` e `pre-push` garantindo pre-flight limpo antes de qualquer commit ou push.
  6. *CLI Corporativa (`src/corporate_engineer/cli.py`)*:
     - Subcomando `corporate-engineer anticipate <prompt>`.
- **Benef├¡cios Esperados**: Sistema completamente unificado, auto-reflexivo e proativo, antecipando riscos e depend├¬ncias em tempo real.
- **Componentes Afetados**: `src/corporate_engineer/models.py`, `src/corporate_engineer/orchestrator/anticipator.py`, `.agents/orchestration/hooks/`, `.agents/hooks.json`, `scripts/install_git_hooks.py`, `src/corporate_engineer/cli.py`, `tests/test_proactive_pipeline.py`.
- **Complexidade**: M├®dia-Alta (M-L).
- **Crit├®rios de Aceite**: Su├¡te de testes TDD verde, 0 erros Ruff/Mypy, todos os 5 hooks testados com sucesso, pre-flight 100% aprovado.

---

### ­ƒö╣ IMP-0026: Tri-Phase Adversarial Loop (Red Team 1.5 ÔåÆ Transcend├¬ncia 1.6 ÔåÆ Verifica├º├úo 1.7)
- **Categoria**: `ORCHESTRATION` | `QUALITY` | `SECURITY` | `TRANSCENDENCE`
- **Status**: `VERIFIED` (Ref: `ADR-028`, `PR-CORP-026.md`)
- **Data de Descoberta**: 2026-11-22
- **Problema / Limita├º├úo Atual**: O fluxo de planejamento atual (Fase 1) elabora planos e metaprompts que seguem diretamente para execu├º├úo/delega├º├úo (Fase 4 e Swarm). Embora eficiente, esse design sofre com a sicofer├¬ncia (*sycophancy*) dos LLMs: planos com premissas fr├ígeis de rede, concorr├¬ncia, permiss├Áes de ferramentas MCP ou edge cases patol├│gicos s├úo aceitos sem contesta├º├úo agressiva. Quando despachados para um Swarm multi-agente, esses planos defeituosos geram desperd├¡cio de dezenas de milhares de tokens, conflitos no Fan-In e mocks ilus├│rios para for├ºar testes a passar.
- **Solu├º├úo Proposta (Loop Dial├®tico Tri-F├ísico Always-On)**:
  1. *Fase 1.5 - Adversarial Red Team Attack (Passada 1)*:
     - Ataque agressivo ao plano arquitetural, DTOs e metaprompt antes de qualquer linha de c├│digo.
     - Executa modelagem de amea├ºas e estresse estrutural: premissas fr├ígeis de performance, limites de concorr├¬ncia/deadlocks, privil├®gios excessivos de ferramentas MCP, acoplamento e pontos ├║nicos de falha (SPOF).
     - Emite `RedTeamAttackReport` com severidades (`CRITICAL`, `HIGH`, `MEDIUM`, `LOW`) e lista de vulnerabilidades conceituais.
  2. *Fase 1.6 - Architecture Transcendence & Hardening (Transcend├¬ncia)*:
     - Em vez de aplicar remendos pontuais (*band-aids*), o motor sintetiza e **transcende** os pontos fracos apontados pelo Red Team.
     - Eleva o n├¡vel de abstra├º├úo: substitui pontos de falha por invariantes formais, estruturas imut├íveis, fallbacks determin├¡sticos, idempot├¬ncia ou desacoplamento por camadas com conten├º├úo de blast radius.
     - Emite `TranscendencePlan` com matriz de resolu├º├úo formal de cada vulnerabilidade.
  3. *Fase 1.7 - Adversarial Re-Verification (Passada 2)*:
     - O Red Team executa uma segunda passada atacando diretamente a s├¡ntese transcendida.
     - Valida se as vulnerabilidades cr├¡ticas foram erradicadas sem introdu├º├úo de complexidade acidental.
     - Emite o veredito final (`VERIFIED` ou `HARDEN_REQUIRED` com limite de 2 voltas) e gera a **Matriz Obrigat├│ria de Chaos Tests** (cen├írios de falha e caminhos negativos que o `tdd-guide` DEVE implementar antes da codifica├º├úo).
  4. *Integra├º├úo Always-On com Hooks e Master Orchestrator*:
     - Acionamento autom├ítico pelo `ProactiveAnticipator` e `AutonomousEngineeringGraph.run_pipeline` quando o n├¡vel de risco for `HIGH` ou `CRITICAL`, ou quando houver aloca├º├úo de `SwarmCoordinator`.
     - Fast-Path bypass autom├ítico via Sistema 1 para tarefas rotineiras de baixo risco (`LOW`), garantindo zero lat├¬ncia desnecess├íria.
     - Hook de pr├®-execu├º├úo bloqueando despacho para Swarm sem selo `VERIFIED` da Fase 1.7.
- **Benef├¡cios Esperados**: Elimina├º├úo do retrabalho por planos furados, economia de milhares de tokens no Swarm, gera├º├úo automatizada de testes de caos para o TDD e arquiteturas ├á prova de bala por design dial├®tico.
- **Componentes Afetados**:
  - `src/corporate_engineer/models.py` (`RedTeamVulnerability`, `RedTeamAttackReport`, `TranscendencePlan`, `ChaosTestCase`, `RedTeamVerdict`).
  - `src/corporate_engineer/orchestrator/adversarial.py` (`AdversarialRedTeam`, `ArchitectureTranscender`, `AdversarialLoopCoordinator`).
  - `src/corporate_engineer/orchestrator/graph.py` (inje├º├úo das fases 1.5, 1.6 e 1.7 no `run_pipeline`).
  - `src/corporate_engineer/orchestrator/swarm.py` (gate adversarial pr├®-fan-out).
  - `src/corporate_engineer/cli.py` (subcomando `corporate-engineer plan dialectic`).
  - `tests/test_adversarial_dialectical_loop.py`.
- **Complexidade**: M├®dia-Alta (M-L).
- **Crit├®rios de Aceite**: Su├¡te de testes TDD cobrindo ataque, transcend├¬ncia e verifica├º├úo, 0 erros Ruff/Mypy, integra├º├úo com `run_pipeline` e bloqueio de despacho de swarm para planos com falhas cr├¡ticas.

---

### ­ƒö╣ IMP-0027: Conex├úo Total de M├│dulos Desconectados, Unifica├º├úo de Cache AST SHA-256 e Enriquecimento E2E
- **Categoria**: `ORCHESTRATION` | `EFFICIENCY` | `ARCHITECTURE` | `QUALITY` | `TRANSCENDENCE`
- **Status**: `VERIFIED` (Ref: `ADR-025`, `PR-CORP-027.md`)
- **Data de Descoberta**: 2026-11-22 (via Swarm Max de Auditoria T├®cnica)
- **Problema / Limita├º├úo Atual**: O framework desenvolveu 25 melhorias de alta fidelidade, mas a auditoria concorrente com 4 agentes do Swarm Max revelou desconex├Áes cr├¡ticas: `BlastRadiusAnalyzer` re-parseava o reposit├│rio sem usar o `CachedASTCodebaseIndexer` (SHA-256); `AutonomousEngineeringGraph.run_pipeline` n├úo consumia `ProactiveAnticipator`, `ASTSelfHealingFixer`, `SurgicalTestRunner`, `SemanticCodeEvaluator` nem `generate_pr_url` com push remoto; `QualityGateRunner` possu├¡a scanner de segredos reduzido e desconectado de `SemanticCodeEvaluator` e `SafeStorageCleaner`; e pacotes com `__init__.py` omitiam exports p├║blicos.
- **Solu├º├úo Proposta**:
  1. *Unifica├º├úo de Cache AST*: Conectar `CachedASTCodebaseIndexer` ao `BlastRadiusAnalyzer` e ao `ContextAwarePromptRefiner.find_ast_symbols()`.
  2. *Amarra├º├úo no AutonomousEngineeringGraph.run_pipeline*: Acionar `ProactiveAnticipator` (PLANNING), `SurgicalTestRunner` (TDD), `ASTSelfHealingFixer` (IMPLEMENT), `SemanticCodeEvaluator` (AUDIT) e `generate_pr_url(ensure_pushed=True)` (DELIVER).
  3. *Unifica├º├úo de Scanners e Gates*: Canonizar `SecretScanner` em `quality/` e enriquecer `QualityGateRunner`.
  4. *Limpeza e API P├║blica*: Exportar s├¡mbolos em `__init__.py` e remover c├│digo morto.
- **Benef├¡cios Esperados**: Opera├º├úo 100% sin├®rgica e unificada do framework, ganho substancial de desempenho em I/O e ciclo de vida aut├┤nomo completo de ponta a ponta.
- **Componentes Afetados**: `src/corporate_engineer/rag/impact.py`, `src/corporate_engineer/prompt/refiner.py`, `src/corporate_engineer/orchestrator/graph.py`, `src/corporate_engineer/quality/gate.py`, `src/corporate_engineer/models.py`, `src/corporate_engineer/__init__.py`.
- **Complexidade**: M├®dia-Alta (M-L).
- **Crit├®rios de Aceite**: Su├¡te de testes TDD verde, 0 erros Ruff/Mypy, `run_pipeline` acionando os motores unificados e pre-flight 100% aprovado.

---

### ­ƒö╣ IMP-0028: Resili├¬ncia Universal de Hooks do Ciclo de Vida e Ativa├º├úo Permanente de Regras Always-On
- **Categoria**: `AUTOMATION` | `ARCHITECTURE` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-027`)
- **Data de Descoberta**: 2026-11-24
- **Problema / Limita├º├úo Atual**: Falhas de amn├®sia do sistema ocorriam por dois motivos: a regra principal `corp-pipeline-orchestrator.md` n├úo continha o frontmatter `trigger: always_on`, impedindo sua inje├º├úo autom├ítica no contexto; e os comandos de hooks configurados em `.agents/hooks.json` usavam caminhos relativos ao subdiret├│rio `.agents/`, falhando silenciosamente com `[Errno 2] No such file or directory` quando disparados a partir da raiz do reposit├│rio pelo Antigravity.
- **Solu├º├úo Proposta**:
  1. *Ativa├º├úo Always-On*: Inser├º├úo do frontmatter `trigger: always_on` no topo de `corp-pipeline-orchestrator.md`.
  2. *Dispatcher Universal de Hooks*: Cria├º├úo de `.agents/orchestration/hooks/run_hook.py` capaz de resolver agnosticamente o workspace root, localizar o interpretador `.venv\Scripts\python.exe` e gerenciar execu├º├úo in-process ou via subprocesso seguro.
  3. *Reconfigura├º├úo de Hooks*: Atualiza├º├úo de todos os 5 eventos em `.agents/hooks.json` (`SessionStart`, `PreInvocation`, `PreToolUse`, `PostToolUse`, `Stop`) para apontarem para o dispatcher universal.
- **Benef├¡cios Esperados**: Elimina├º├úo completa de amn├®sia operacional, inje├º├úo de contexto garantida em 100% das sess├Áes e resili├¬ncia total na execu├º├úo de hooks.
- **Componentes Afetados**: `.agents/rules/corp-pipeline-orchestrator.md`, `.agents/orchestration/hooks/run_hook.py`, `.agents/hooks.json`, `tests/test_hook_resilience_and_rule_triggers.py`.
- **Complexidade**: Baixa-M├®dia (S-M).
- **Crit├®rios de Aceite**: 100% dos testes em `test_hook_resilience_and_rule_triggers.py` passando, 0 erros Ruff/Mypy, hooks executando sem erro.

---

### ­ƒö╣ IMP-0029: Continuous Capability Auto-Wiring & Invariante de Pot├¬ncia M├íxima (Zero C├│digo ├ôrf├úo)
- **Categoria**: `QUALITY` | `ARCHITECTURE` | `ORCHESTRATION` | `TRANSCENDENCE`
- **Status**: `VERIFIED` (Ref: `ADR-029`, `PR-CORP-029.md`)
- **Data de Descoberta**: 2026-11-24
- **Problema / Limita├º├úo Atual**: M├│dulos e recursos rec├®m-criados corriam o risco de permanecer desconectados (sem re-exporta├º├úo em `__init__.py`, sem flags na CLI, sem testes associados ou sem integra├º├úo ao pipeline aut├┤nomo), gerando "d├¡vida de desconex├úo" e operando abaixo do potencial m├íximo.
- **Solu├º├úo Proposta**:
  1. *Invariante 9*: Estabelecer no `AGENTS.md` e `GEMINI.md` a regra mandat├│ria de que toda nova implementa├º├úo deve estar conectada nos 5 elos (contratos DTO, exporta├º├úo p├║blica, CLI, prompt refiner e pipeline aut├┤nomo).
  2. *Auditor Est├ítico de Auto-Conex├úo*: Implementar `CapabilityWiringAuditor` em `src/corporate_engineer/quality/wiring_auditor.py` para verificar AST, imports, exports p├║blicos, cobertura de testes e orfandade de c├│digo.
  3. *CLI Flag e Pipeline Integration*: Adicionar flag `--wiring` ao comando `audit` e acoplar a verifica├º├úo ao `QualityGateRunner` e ├á fase de `AUDIT` do `AutonomousEngineeringGraph.run_pipeline`.
  4. *Auto-Conex├úo Ativa*: Conectar e exportar todos os 9 m├│dulos que estavam desconectados em `orchestrator`, `quality`, `system_one` e no m├│dulo raiz.
- **Benef├¡cios Esperados**: Garantia automatizada de 100% de pot├¬ncia em todas as capacidades do framework, zero m├│dulos ├│rf├úos e feedback preventivo imediato no pre-flight.
- **Componentes Afetados**: `src/corporate_engineer/models.py`, `src/corporate_engineer/quality/wiring_auditor.py`, `src/corporate_engineer/quality/gate.py`, `src/corporate_engineer/cli/commands/quality.py`, `src/corporate_engineer/orchestrator/graph.py`, `AGENTS.md`, `GEMINI.md`, `.agents/rules/corporate-quality-gate.md`, `tests/test_auto_wiring_integrity.py`.
- **Complexidade**: M├®dia-Alta (M-L).
- **Crit├®rios de Aceite**: 100% dos testes em `test_auto_wiring_integrity.py` passando, comando `audit --wiring` validando 0 m├│dulos desconectados, pre-flight 100% aprovado.

---

### ­ƒö╣ IMP-0030: Resili├¬ncia de Concorr├¬ncia, Sincroniza├º├úo & Elimina├º├úo de Erros Silenciosos (Pacote 1)
- **Categoria**: `RELIABILITY` | `ARCHITECTURE` | `ORCHESTRATION`
- **Status**: `VERIFIED` (Ref: `ADR-030`, `PR-CORP-030.md`)
- **Data de Descoberta**: 2026-11-24
- **Problema / Limita├º├úo Atual**: A auditoria s├¬nior identificou vulnerabilidades cr├¡ticas em protocolos e concorr├¬ncia:
  1. `git_utils.py:158-171`: `is_branch_pushed()` retorna `True` quando `git rev-parse` falha com erro n├úo-zero, falsificando sincroniza├º├úo com origin.
  2. `mcp/client.py:255-273`: `call_tool()` no cliente SSE extrai `res.get("result", {}).get("isError")`, mas erros JSON-RPC 2.0 v├¬m na chave raiz `error`, fazendo com que erros do servidor MCP sejam reportados como sucesso (`is_error=False`).
  3. `orchestrator/swarm.py:95-133, 189-196`: `dispatch_task()` inicializa `success = True` e nunca atualiza para `False` quando a chamada falha, fazendo `run_fan_out()` aprovar delibera├º├Áes mesmo com falhas de ferramentas.
  4. `telemetry/tracer.py:44-56`: `AgentTracer` usa `threading.local` para `_active_stack`, causando vazamento de contexto e corrup├º├úo de hierarquia entre coroutines ass├¡ncronas concorrentes na mesma thread.
  5. `mcp/hub.py:22-147`: Falta de travas de concorr├¬ncia (`_lock`) causando race conditions e `RuntimeError` durante itera├º├úo/modifica├º├úo simult├ónea de servidores e ferramentas por m├║ltiplos agentes.
  6. `orchestrator/swarm.py:44`: Uso de `threading.Lock` n├úo-reentrante ao inv├®s de `threading.RLock`.
- **Solu├º├úo Proposta**:
  1. Validar `proc_head.returncode != 0` em `is_branch_pushed()` retornando `False` com warning explicativo.
  2. Inspecionar envelope de erro `if "error" in res:` no cliente MCP, marcando `is_error=True`.
  3. Setar `success = False` em `dispatch_task()` do Swarm quando a ferramenta falhar e checar `r.success and not r.error` em `run_fan_out()`.
  4. Migrar `_active_stack` no `AgentTracer` de `threading.local` para `contextvars.ContextVar`.
  5. Implementar `self._lock = threading.RLock()` em `MCPEnterpriseHub` e migrar `SwarmCoordinator` para `RLock`.
- **Benef├¡cios Esperados**: Concorr├¬ncia 100% thread-safe e async-safe, elimina├º├úo de falsos sucessos operacionais e garantia estrita do protocolo de push remoto.
- **Componentes Afetados**: `src/corporate_engineer/git_utils.py`, `src/corporate_engineer/mcp/client.py`, `src/corporate_engineer/mcp/hub.py`, `src/corporate_engineer/orchestrator/swarm.py`, `src/corporate_engineer/telemetry/tracer.py`.
- **Complexidade**: M├®dia-Alta (M-L).
- **Crit├®rios de Aceite**: Su├¡te TDD cobrindo todos os cen├írios com 100% PASS, 0 erros de linter e tipagem estrita.

---

### ­ƒö╣ IMP-0031: Blindagem de Qualidade, Seguran├ºa & Sandboxing de Muta├º├úo (Pacote 2)
- **Categoria**: `QUALITY` | `SECURITY`
- **Status**: `VERIFIED` (Ref: `ADR-031`, `PR-CORP-031.md`)
- **Data de Descoberta**: 2026-11-24
- **Problema / Limita├º├úo Atual**: O sandbox tempor├írio de muta├º├úo omitia `src/` do PYTHONPATH, testando c├│digo n├úo-mutado; o scanner de segredos possu├¡a bypass para chaves modernas da OpenAI (`sk-proj-`, `sk-svcacct-`, `sk-live-` com `_` / `-`) e Anthropic (`sk-ant-api03-...`); o Storage Cleaner aceitava ra├¡zes de disco (`C:\`, `/`), `Path.home()`, diret├│rios de sistema, symlinks e prefixos OneDrive corporativos como seguros para dele├º├úo; a re-verifica├º├úo da Fase 1.7 Adversarial retornava sempre `is_blocked=False` sem valida├º├úo real.
- **Solu├º├úo Proposta**: Injetar `src/` prioritariamente no PYTHONPATH do sandbox de muta├º├úo com guarda PEP 420 e fallback de c├│pia; sincronizar regexes modernas de OpenAI/Anthropic/AWS nas 3 c├│pias autorizadas (`secret_scanner.py`, `tool_security_guard.py` e `.agents/skills/corp-pipeline/scripts/secret_scanner.py`); blindar `is_path_safe()` em 13 camadas no Storage Cleaner; implementar re-verifica├º├úo genu├¡na em 5 etapas na Fase 1.7 do `AdversarialRedTeam`, refinamento em loop de 2 rodadas e `arch_summary` real em `ArchitectureTranscender`.
- **Benef├¡cios Esperados**: Blindagem contra acidentes catastr├│ficos no SO, efic├ícia real dos testes de muta├º├úo contra c├│digo mutado, erradica├º├úo de falsos negativos em vazamentos de credenciais modernas e ciclo dial├®tico adversarial efetivo.
- **Componentes Afetados**: `src/corporate_engineer/quality/mutation.py`, `src/corporate_engineer/quality/secret_scanner.py`, `src/corporate_engineer/quality/tool_security_guard.py`, `.agents/skills/corp-pipeline/scripts/secret_scanner.py`, `src/corporate_engineer/quality/storage_cleaner.py`, `src/corporate_engineer/orchestrator/adversarial.py`, `tests/test_imp0031_mutation_sandbox.py`, `tests/test_imp0031_security_and_storage.py`, `tests/test_imp0031_adversarial_reverification.py`.
- **Complexidade**: M├®dia-Alta (M-L).
- **Crit├®rios de Aceite**: 52 novos casos de teste IMP-0031 PASS (361/361 testes globais PASS), 0 erros Ruff/Mypy, Secret Scan PASS e 48/48 m├│dulos auto-wired.

---

### ­ƒö╣ IMP-0032: Integridade da CLI, Output Contratos & Dynamic Hook Dispatching (Pacote 3)
- **Categoria**: `ARCHITECTURE` | `AUTOMATION`
- **Status**: `VERIFIED` (Ref: `ADR-033`, `PR-CORP-036.md`)
- **Data de Descoberta**: 2026-11-24
- **Problema / Limita├º├úo Atual**: O `run_hook.py` possui whitelist est├ítica rejeitando hooks din├ómicos em `.venv`; comandos CLI vazam texto informativo no `stdout` quando `--format json` ├® solicitado com `--output`; o comando `eval` aprova diret├│rios inexistentes com nota 100%; o comando `mcp` sem a├º├úo retorna 0 silenciosamente.
- **Solu├º├úo Proposta**: Implementar descoberta din├ómica de hooks via `runpy.run_path`; redirecionar logs informativos para `sys.stderr` em sa├¡das JSON; validar exist├¬ncia de alvos em `eval`; tornar subcomando `mcp` obrigat├│rio.
- **Benef├¡cios Esperados**: Conformidade estrita com padr├Áes POSIX CLI, usabilidade e suporte universal a qualquer hook de ciclo de vida.
- **Componentes Afetados**: `.agents/orchestration/hooks/run_hook.py`, `src/corporate_engineer/cli/commands/rag.py`, `src/corporate_engineer/cli/commands/mcp.py`, `src/corporate_engineer/cli/commands/prompt.py`.
- **Complexidade**: M├®dia (M).
- **Crit├®rios de Aceite**: Testes CLI cobrindo sa├¡das JSON v├ílidas, exit codes corretos e disparo din├ómico de hooks.

---

### ­ƒö╣ IMP-0033: AI Systems, RAG Cache Starvation & Unifica├º├úo de D├¡vidas T├®cnicas (Pacote 4)
- **Categoria**: `EFFICIENCY` | `MAINTAINABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-033`, `PR-CORP-036.md`)
- **Data de Descoberta**: 2026-11-24
- **Problema / Limita├º├úo Atual**: Em `CachedASTCodebaseIndexer.get_all_symbol_names()`, se um arquivo est├í em cache, o rastreamento da base inteira ├® pulado; a acur├ícia no Benchmark divide por `successful_runs` ao inv├®s de `total_runs`; o validador LoRA de Remotion confunde generics TS com JSX unclosed tags; `prompt/refiner.py` mant├®m refer├¬ncia ao mon├│lito deletado `cli.py`.
- **Solu├º├úo Proposta**: Corrigir starvation de cache AST; corrigir f├│rmula de acur├ícia estat├¡stica no Benchmark; aprimorar regex de tags JSX em Remotion; limpar refer├¬ncias a arquivos mortos e unificar helpers de formata├º├úo CLI.
- **Benef├¡cios Esperados**: Precis├úo do ├¡ndice AST, m├®tricas confi├íveis de benchmark e elimina├º├úo de d├¡vidas t├®cnicas acumuladas.
- **Componentes Afetados**: `src/corporate_engineer/rag/cached_ast_indexer.py`, `src/corporate_engineer/system_one/benchmark.py`, `src/corporate_engineer/lora/validator.py`, `src/corporate_engineer/prompt/refiner.py`.
- **Complexidade**: M├®dia-Alta (M-L).
- **Crit├®rios de Aceite**: Testes de RAG e benchmark aprovados, zero refer├¬ncias obsoletas.

---

### ­ƒö╣ IMP-0034: Sincroniza├º├úo de Regexes Modernos de Segredos no `LoraVertexExporter`
- **Categoria**: `SECURITY`
- **Status**: `VERIFIED` (Ref: `ADR-032`, `PR-CORP-035.md`)
- **Data de Descoberta**: 2026-11-25
- **Problema / Limita├º├úo Atual**: `src/corporate_engineer/lora/exporter.py` (linha 17) utiliza o padr├úo legado `re.compile(r"sk-[0-9A-Za-z]{20,}")` em `SECRET_PATTERNS`, o que n├úo captura chaves modernas com h├¡fen ou underscore (`sk-proj-...`, `sk-svcacct-...`, `sk-live-...`, `sk-ant-api03-...`) durante a reda├º├úo autom├ítica de arquivos `.jsonl` exportados para fine-tuning LoRA.
- **Solu├º├úo Proposta**: Sincronizar `LoraVertexExporter` com os padr├Áes can├┤nicos de OpenAI e Anthropic definidos em `CanonicalSecretScanner` (`src/corporate_engineer/quality/secret_scanner.py`) e adicionar teste de regress├úo dedicado em `tests/test_gemini_lora_pipeline.py`.
- **Benef├¡cios Esperados**: Elimina├º├úo de risco de vazamento de credenciais modernas em datasets `.jsonl` exportados para fine-tuning.
- **Componentes Afetados**: `src/corporate_engineer/lora/exporter.py`, `tests/test_gemini_lora_pipeline.py`.
- **Complexidade**: Baixa (S).
- **Riscos**: M├¡nimos; manter prote├º├úo contra falsos positivos em tokens textuais curtos iniciados por `sk-`.
- **Crit├®rios de Aceite**: Testes unit├írios de regress├úo comprovando reda├º├úo de chaves `sk-proj-`, `sk-svcacct-`, `sk-live-` e `sk-ant-api03-` no exportador LoRA, al├®m de Pre-Flight 100% aprovado.

---

### ­ƒö╣ IMP-0035: Hardening `shell=False` no `LocalMCPToolAdapter`, Higiene Git & `README.md` (Pacote P0)
- **Categoria**: `SECURITY` | `MAINTAINABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-032`, `PR-CORP-035.md`)
- **Data de Descoberta**: 2026-11-26
- **Problema / Limita├º├úo Atual**: `LocalMCPToolAdapter._handle_shell()` (`src/corporate_engineer/mcp/client.py`) valida apenas `tokens[0]` e executa com `shell=True`, permitindo bypass via encadeamento (`&&`, `||`, `;`, `|`), redirecionamento ou execu├º├úo inline (`python -c`). Al├®m disso, `src/corporate_engineer.egg-info/` est├í rastreado no Git, registros `.agents/orchestration/` cont├¬m paths `file:///e:/...`, scripts pessoais de tuning Windows est├úo misturados ao framework e o `README.md` n├úo documenta o pacote Python nem a CLI.
- **Solu├º├úo Proposta**: Refatorar `_handle_shell()` para `shlex.split` + `shell=False` com bloqueio de metacaracteres de shell e flags inline (`-c`, `-e`, `--eval`), remover `.egg-info` do Git, substituir links locais por caminhos relativos, remover os scripts/docs pessoais de Windows e reescrever o `README.md` com arquitetura, instala├º├úo, CLI e status honesto.
- **Benef├¡cios Esperados**: Elimina├º├úo de vetor cr├¡tico de command injection, reposit├│rio limpo e apresenta├º├úo profissional para avalia├º├úo t├®cnica.
- **Componentes Afetados**: `src/corporate_engineer/mcp/client.py`, `tests/test_mcp_client.py`, `README.md`, `.agents/orchestration/*-registry.md`, `src/corporate_engineer.egg-info/`, remo├º├úo de `scripts/*windows*`, `scripts/*interview*`, `docs/architecture/windows_optimization_architecture.md`, `tests/test_windows_optimization_scripts.py`.
- **Complexidade**: M├®dia (M).
- **Crit├®rios de Aceite**: Testes TDD comprovando bloqueio de `&&`, `;`, `|`, `python -c` e funcionamento normal de `python --version` com `shell=False`; zero links `file:///e:/` nos registros; `egg-info` fora do ├¡ndice Git; Pre-Flight 100% verde.

---

### ­ƒö╣ IMP-0036: Integridade e Infer├¬ncia Real nos Motores `System-One` (`ONNX`, `Outlines`, `Trainer`)
- **Categoria**: `ARCHITECTURE` | `EFFICIENCY`
- **Status**: `VERIFIED` (Ref: `ADR-033`, `PR-CORP-036.md`)
- **Data de Descoberta**: 2026-11-26
- **Problema / Limita├º├úo Atual**: `ONNXNLIDecisionEngine` delega 100% ao `HeuristicDecisionEngine` mesmo quando `has_model()` ├® `True` (rotulando `engine_name="onnx-nli"`); `OutlinesDecisionEngine` reinstancia `Qwen/Qwen2.5-0.5B-Instruct` dentro de `decide_choice()` a cada chamada; `SystemOneTrainer.generate_colab_recipe()` apenas imprime mensagem de exporta├º├úo ONNX sem converter o modelo.
- **Solu├º├úo Proposta**: Implementar carregamento lazy + infer├¬ncia real via `onnxruntime` (ou explicitar `engine_name="heuristic-fallback"` sempre que heur├¡stica rodar), cachear o modelo no `OutlinesDecisionEngine` e implementar exporta├º├úo ONNX real (`optimum` / `torch.onnx`) na receita Colab.
- **Benef├¡cios Esperados**: Elimina├º├úo de m├®tricas/labels enganosos e execu├º├úo real de SLM local quando habilitado.
- **Componentes Afetados**: `src/corporate_engineer/system_one/nli_engine.py`, `src/corporate_engineer/system_one/outlines_engine.py`, `src/corporate_engineer/system_one/trainer.py`, `tests/test_system_one*.py`.
- **Complexidade**: Alta (L).

---

### ­ƒö╣ IMP-0037: Suporte Real a `text/event-stream` (SSE) no `RemoteMCPSSEClient`
- **Categoria**: `INTEGRATION` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-034`, `PR-CORP-037.md`)
- **Data de Descoberta**: 2026-11-26
- **Problema / Limita├º├úo Atual**: `RemoteMCPSSEClient._send_request()` envia `POST` s├¡ncrono esperando JSON puro (`json.loads`), falhando caso o servidor responda `Content-Type: text/event-stream` com frames `event:` / `data:`.
- **Solu├º├úo Proposta**: Implementar parser de frames SSE (`text/event-stream`) sobre o stream HTTP mantendo compatibilidade com respostas `application/json`.
- **Componentes Afetados**: `src/corporate_engineer/mcp/client.py`, `tests/test_mcp_client.py`.
- **Complexidade**: M├®dia (M).

---

### ­ƒö╣ IMP-0038: Executores Plug├íveis Reais no `SwarmCoordinator` & `AutonomousEngineeringGraph`
- **Categoria**: `ORCHESTRATION` | `ARCHITECTURE`
- **Status**: `VERIFIED` (Ref: `ADR-034`, `PR-CORP-037.md`)
- **Data de Descoberta**: 2026-11-26
- **Problema / Limita├º├úo Atual**: `SwarmCoordinator.dispatch_task()` retorna strings fixas de `ROLE_SPECIALIZATIONS` e invoca ferramentas MCP com `{}`; `AutonomousEngineeringGraph.run_pipeline()` grava stub em mem├│ria na fase `IMPLEMENT` sem executar um agente/executor real.
- **Solu├º├úo Proposta**: Introduzir protocolo `AgentExecutor` / `RoleAnalyzer` plug├ível (com analisadores locais baseados em AST/Ruff/Mypy/SecretScanner por padr├úo e hook opcional para LLM), sinalizando explicitamente modo determin├¡stico vs LLM nos relat├│rios.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/swarm.py`, `src/corporate_engineer/orchestrator/graph.py`, `src/corporate_engineer/models.py`.
- **Complexidade**: Alta (L).

---

### ­ƒö╣ IMP-0039: Auditoria por Imports AST Reais no `CapabilityWiringAuditor`
- **Categoria**: `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-034`, `PR-CORP-037.md`)
- **Data de Descoberta**: 2026-11-26
- **Problema / Limita├º├úo Atual**: `CapabilityWiringAuditor.audit()` verifica cobertura de testes por busca de substring (`mod_stem in t_content`), sujeita a falsos positivos quando um nome aparece em coment├írio ou string.
- **Solu├º├úo Proposta**: Inspecionar n├│s `ast.Import` e `ast.ImportFrom` nos arquivos `tests/test_*.py` para validar vincula├º├úo sem├óntica real.
- **Componentes Afetados**: `src/corporate_engineer/quality/wiring_auditor.py`, `tests/test_auto_wiring_integrity.py`.
- **Complexidade**: Baixa-M├®dia (S-M).

---

### ­ƒö╣ IMP-0040: Imutabilidade Estrita (`ConfigDict(frozen=True)`) nos Modelos Pydantic v2
- **Categoria**: `MAINTAINABILITY` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-035`)
- **Data de Descoberta**: 2026-11-26
- **Problema / Limita├º├úo Atual**: Os DTOs em `src/corporate_engineer/models.py` s├úo mut├íveis por padr├úo, permitindo muta├º├úo in-place em relat├│rios e estados, contrariando a regra de imutabilidade do projeto.
- **Solu├º├úo Proposta**: Adotar `model_config = ConfigDict(frozen=True)` nos DTOs de contrato/relat├│rio e atualizar pontos de constru├º├úo para usar `model_copy(update=...)`.
- **Componentes Afetados**: `src/corporate_engineer/models.py`, consumidores em `src/corporate_engineer/` e `tests/`.
- **Complexidade**: M├®dia (M).

---

### ­ƒö╣ IMP-0041: Curadoria e Enxugamento de `.agents/skills/` (DAILY vs LIBRARY)
- **Categoria**: `MAINTAINABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-035`)
- **Data de Descoberta**: 2026-11-26
- **Problema / Limita├º├úo Atual**: O diret├│rio `.agents/skills/` cont├®m 331 pastas (em sua maioria skills gen├®ricas de outras stacks como Perl, Yoruba, Cisco IOS, Laravel, Swift), gerando ru├¡do visual e impress├úo de bloat gerado por IA na avalia├º├úo do reposit├│rio.
- **Solu├º├úo Proposta**: Manter apenas as skills core usadas pelo `corporate-engineer` (Python, TDD, Security, MCP, Corp-Pipeline, Architecture) e mover ou referenciar o cat├ílogo externo via documenta├º├úo/├¡ndice sob demanda.
- **Componentes Afetados**: `.agents/skills/`, `.agents/skills-library/`, `.agents/orchestration/skills-registry.md`, `.agents/ecc-install-state.json`.
- **Complexidade**: Baixa-M├®dia (S-M).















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

### ­ƒö╣ IMP-0043: Red Team + Transcend├¬ncia Autom├íticos no `PreInvocation`, Planejamento `MEDIUM`/`HIGH` & Tool MCP `dialectic`
- **Categoria**: `ORCHESTRATION` | `ARCHITECTURE` | `CAPABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-037`, `PR #42` / `PR-CORP-044.md`)
- **Data**: `2026-11-29`
- **Problema**: No fluxo interativo do chat, `PreInvocation` acionava apenas `PromptRefiner` e `SystemOneRouter`, deixando `AdversarialRedTeam` + `ArchitectureTranscender` restritos ├á CLI (`run`/`dialectic`), e o servidor MCP n├úo expunha `dialectic`.
- **Solu├º├úo**: Acoplamento do `AdversarialLoopCoordinator` em `ProactiveAnticipator.anticipate()` e `hooks_runner.generate_pre_invocation_hook_output()` para risco `MEDIUM`/`HIGH` (respeitando teto `<= 300` chars no turno 1 e fast-path em `LOW`), adi├º├úo da tool read-only `dialectic` em `CorporateEngineerMCPServer` e acoplamento obrigat├│rio nas regras/workflows de planejamento.
- **Componentes**: `models.py`, `orchestrator/anticipator.py`, `orchestrator/hooks_runner.py`, `mcp/server.py`, `.agents/rules/corp-pipeline-orchestrator.md`, `.agents/workflows/plan.md`, `.agents/skills/plan_v2/SKILL.md`, `docs/adr/ADR-037-preinvocation-redteam-transcendence-and-mcp-dialectic.md`, `tests/test_preinvocation_redteam_and_mcp_dialectic.py`.

---

### ­ƒö╣ IMP-0044: Fallback de Resolu├º├úo `python` (`py` / `sys.executable`) & Inje├º├úo de `.venv` no `PATH` em `launch_mcp.py`
- **Categoria**: `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `PR-CORP-045.md` / `PR #43`)
- **Data**: `2026-11-29`
- **Problema**: Em sess├Áes sem `python` no `PATH` global (ex.: Windows Sandbox `WDAGUtilityAccount` executando `.venv\Scripts\pytest` diretamente conforme `AGENTS.md`), `test_workspace_plugin_logo_and_plugin_root_cwd_resolution` falhava em `shutil.which("python")` e `launch_mcp.py` n├úo propagava o diret├│rio do `.venv` para o `PATH` dos subprocessos MCP.
- **Solu├º├úo**: Adicionado helper `_resolve_mcp_command()` em `tests/test_mcp_server_and_plugin.py` (com fallback para `py` no Windows e `sys.executable`) e `build_child_env()` em `.agents/plugins/corporate-engineer/launch_mcp.py` para prepender `target_python.parent` ao `PATH` do processo filho, al├®m de 2 testes Shift-Left TDD dedicados.
- **Componentes**: `.agents/plugins/corporate-engineer/launch_mcp.py`, `tests/test_mcp_server_and_plugin.py`.

---

### ­ƒö╣ IMP-0045: Staff Tech Lead & Mentor Engine Autom├ítico (ADR-038)
- **Categoria**: `CAPABILITY` | `TRANSCENDENCE`
- **Status**: `VERIFIED` (Ref: `ADR-038`, `PR #44` / `PR-CORP-046.md`, mergeado em `origin/main` `078c369`)
- **Data**: `2026-11-29`
- **Problema**: O pipeline entregava c├│digo, ADRs e relat├│rios t├®cnicos sem traduzir as decis├Áes em analogia did├ítica, macetes pr├íticos de produ├º├úo e defesa estruturada de entrevista n├¡vel Senior/Staff.
- **Solu├º├úo**: `StaffMentorEngine` ancorado em AST/`BlastRadiusAnalyzer`/`AdversarialLoopCoordinator`, DTOs `_FrozenDTO`, disparo adaptativo por risco no `ProactiveAnticipator`/`PreInvocation` (`MENTOR:TIP` vs `MENTOR:FULL`), subcomando CLI `staff-brief`, tool MCP read-only `staff_brief`, skill `DAILY` `staff-mentor` e persona `staff-tech-lead-mentor.md`.
- **Componentes**: `models.py`, `orchestrator/staff_mentor.py`, `orchestrator/anticipator.py`, `orchestrator/hooks_runner.py`, `prompt/refiner.py`, `cli/{commands/orchestrator,parser,main}.py`, `mcp/server.py`, `.agents/{agents/staff-tech-lead-mentor.md,skills/staff-mentor/,rules/corp-pipeline-orchestrator.md,skills/corp-pipeline/,skills/plan_v2/}`, `docs/adr/ADR-038-staff-tech-lead-mentor-and-interview-engine.md`, `tests/test_staff_mentor_engine.py`.
- **Pre-Flight**: `455/455 PASS` em `origin/main` (`078c369`), Ruff `0` erros, Mypy `0` erros, Secret Scan `0`, `audit --wiring` PASS (`50/50`).

---

### ­ƒö╣ IMP-0046: Unifica├º├úo das Fases Completas no Pipeline Principal & FSM (ADR-039)
- **Categoria**: `ORCHESTRATION` | `ARCHITECTURE`
- **Status**: `VERIFIED` (Ref: `ADR-039`, `PR #45` / `PR-CORP-047.md`, mergeado em `origin/main` `63868d6`)
- **Data**: `2026-11-29`
- **Problema**: `corp-pipeline-orchestrator.md`, `corp-pipeline/SKILL.md` e a m├íquina de estados `AutonomousEngineeringGraph` / `DAG_PHASES` n├úo expunham as fases completas (`0`, `1`, `1.5 Red Team`, `1.6 Transcend├¬ncia`, `1.7 Re-Verifica├º├úo / Chaos Matrix`, `Gate 1`, `2 TDD`, `3 Implement`, `4 Audit`, `5 Deliver / Gate 2`, `6 State`) no pipeline principal.
- **Solu├º├úo**: Adicionados `step_red_team()`, `step_transcend()`, `step_reverify()` e campos frozen (`adversarial_verdict`, `chaos_matrix`, `structural_invariants`, `phase_history`) em `AgentState`/`graph.py`, atualizados `DAG_PHASES`, `DAG_TRANSITIONS`, `fsm_to_mermaid()`, `PromptRefiner` e unificados os fluxos de `corp-pipeline-orchestrator.md`, `corp-pipeline/SKILL.md` e `workflow-registry.md`.
- **Componentes**: `models.py`, `orchestrator/graph.py`, `cli/commands/orchestrator.py`, `prompt/refiner.py`, `.agents/{rules/corp-pipeline-orchestrator.md,skills/corp-pipeline/SKILL.md,orchestration/workflow-registry.md}`, `docs/adr/ADR-039-complete-pipeline-phases-and-fsm-dialectic.md`, `tests/test_complete_pipeline_phases.py`.
- **Pre-Flight**: `463/463 PASS` p├│s-merge na `main`, Ruff `0` erros, Mypy `0` erros, Secret Scan `0`, `audit --wiring` PASS (`50/50`).

---

### ­ƒö╣ IMP-0047: ONNX Runtime Padr├úo no Sistema 1, Launcher Cross-Platform MCP & Zero Fallbacks Silenciosos (ADR-040)
- **Categoria**: `RELIABILITY` | `ARCHITECTURE` | `OBSERVABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-040`, `PR #46` / `PR-CORP-048.md`, mergeado em `origin/main` `421b563`)
- **Data**: `2026-12-01`
- **Problema**: `SystemOneRouter()` e `decide --engine auto` instanciavam `HeuristicDecisionEngine()` por padr├úo; fallbacks de ONNX/Outlines/hooks eram silenciosos sem log estruturado em `stderr`; `mcp_config.json` e `.agents/hooks.json` dependiam de `python`/`py` no `PATH` global antes da `.venv`.
- **Solu├º├úo**: Camada central `src/corporate_engineer/telemetry/fallback.py` (`FallbackEvent`, `emit_fallback_event`, `capture_fallback_events` via `stderr` JSON sem poluir `stdout`), `ONNXNLIDecisionEngine` padr├úo em `SystemOneRouter` e `decide --engine auto` com auto-descoberta de `models/*.onnx` e propaga├º├úo de `engine_name`/`fallback_reason`/`fallback_warnings`, wrapper Node `launch_mcp.mjs` em `mcp_config.json`, prioridade `.venv` em `.agents/hooks.json` e logs JSON de fallback em `launch_mcp.py`, `run_hook.py` e `proactive_advisor.py`.
- **Componentes**: `pyproject.toml`, `models.py`, `telemetry/{__init__.py,fallback.py}`, `__init__.py`, `prompt/refiner.py`, `system_one/{nli_engine.py,outlines_engine.py,router.py}`, `orchestrator/{anticipator.py,hooks_runner.py}`, `cli/commands/{system_one.py,orchestrator.py}`, `.agents/{hooks.json,orchestration/hooks/{run_hook.py,proactive_advisor.py},plugins/corporate-engineer/{launch_mcp.mjs,launch_mcp.py,mcp_config.json}}`, `docs/adr/ADR-040-onnx-default-mcp-wrapper-and-observable-fallbacks.md`, `tests/test_fallback_telemetry_and_onnx_default.py`.
- **Pre-Flight**: P├│s-merge `origin/main` (`63868d6`), Ruff `0` erros, Mypy `0` erros, Secret Scan `0`, `audit --wiring` PASS (`51/51`).

---

### ­ƒö╣ IMP-0048: `EnvironmentDoctor`, Auto-Remedia├º├úo em Escopo Seguro & Pol├¡tica `Resolution-First` (ADR-041)
- **Categoria**: `RELIABILITY` | `AUTOMATION` | `TRANSCENDENCE`
- **Status**: `VERIFIED` (Ref: `ADR-041`, `PR-CORP-049.md` / `PR #47` `71eed4c`)
- **Data**: `2026-12-01`
- **Problema**: Depend├¬ncias de runtime (como `msvcp140.dll`/`vcruntime140*.dll` para `onnxruntime` no Windows Sandbox) geravam apenas avisos passivos via `FallbackEvent`, sem auto-reparo fechado em escopo `SAFE_LOCAL`, e modelos CausalLM (`models/model.onnx`) n├úo possu├¡am guarda contra pontua├º├úo indevida de vocabul├írio.
- **Solu├º├úo**: `EnvironmentDoctor` (`quality/doctor.py`) com loop `Probe -> Remediate (SAFE_LOCAL) -> Re-Verify -> Circuit Breaker`, `register_windows_dll_directories()` + `msvc-runtime` no extra `[onnx]` (`onnxruntime 1.32.0` carregando nativamente na `.venv`), guarda `CausalLM` em `nli_engine.py`, CLI `doctor [--fix]`, tool MCP read-only `env_doctor`, `ProactiveAnticipator.doctor_summary` e diretriz `Resolution-First` em `corp-pipeline-orchestrator.md`.
- **Componentes**: `pyproject.toml`, `models.py`, `telemetry/fallback.py`, `quality/{doctor.py,__init__.py}`, `__init__.py`, `system_one/nli_engine.py`, `orchestrator/{anticipator.py,hooks_runner.py}`, `prompt/refiner.py`, `cli/{commands/quality.py,parser.py,main.py}`, `mcp/server.py`, `.agents/rules/corp-pipeline-orchestrator.md`, `docs/adr/ADR-041-environment-doctor-and-resolution-first-auto-remediation.md`, `tests/test_doctor.py`.
- **Pre-Flight**: `477/477 PASS` (`95.60s`), Ruff `0` erros (`208` arquivos), Mypy `0` erros (`116` arquivos), Secret Scan `0`, `audit --wiring` PASS (`52/52`).

---

### ­ƒö╣ IMP-0049: Sistema 1 Dual (`Cross-Encoder NLI` + `CausalLM` Target-Token Scoring) & Extrator de Dataset Real Anti-Leakage (ADR-042)
- **Categoria**: `EFFICIENCY` | `ARCHITECTURE` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-042`, `PR #48` `a168335` + follow-up `PR-CORP-051.md` na branch `perf/IMP-0049-nli-alignment-and-batching`)
- **Data**: `2026-12-01`
- **Problema**: `SystemOneTrainer` gerava apenas receita `CausalLM` (`Qwen2.5-0.5B-Instruct`, `vocab_size=151936`) bloqueada pela guarda NLI em `ONNXNLIDecisionEngine` (`len(logits) > 1000`), e `SystemOneDatasetGenerator` dependia de ~46 templates sint├®ticos sem extra├º├úo real do reposit├│rio nem split anti-leakage.
- **Solu├º├úo**: Arquitetura Dual em `SystemOneTrainer` (`training_mode="nli"` padr├úo via `AutoModelForSequenceClassification` + `ORTModelForSequenceClassification` Int8 e modo `"causal_lm"` opcional), leitura de `id2label` de `config.json` e scoring calibrado de tokens-alvo (`allow_causal_lm_scoring=False` por padr├úo) em `ONNXNLIDecisionEngine`, e novo `RepoDatasetExtractor` colhendo `git log`, ADRs e backlog com sanitiza├º├úo `CanonicalSecretScanner`, deduplica├º├úo SHA-256, split agrupado por `source_group` e s├¡ntese de pares NLI.
- **Componentes**: `models.py`, `system_one/{repo_extractor,nli_engine,trainer,__init__}.py`, `__init__.py`, `cli/commands/system_one.py`, `prompt/refiner.py`, `docs/adr/ADR-042-system-one-dual-onnx-nli-and-real-repo-dataset.md`, `tests/test_system_one_dual_and_repo_extractor.py`.

---

### ­ƒö╣ IMP-0050: Sistema 1 Onda 2 ÔÇö Triagem Sem├óntica de Falhas, Poda AST/MCP, Juiz Red Team NLI & Guarda `PreToolUse`
- **Categoria**: `QUALITY` | `SECURITY` | `EFFICIENCY`
- **Status**: `VERIFIED` (Ref: `ADR-043`, `PR-CORP-052`, branch `feat/IMP-0050-system-one-wave2-semantic-triage-and-guards`; Pre-Flight `495/495 PASS`, `53/53` wired)
- **Data**: `2026-12-01`
- **Problema**: `triage_failure`, `prune_context` (`system_one/router.py`), `prune_tools_for_prompt` (`mcp/hub.py`), estimativa de risco em `ProactiveAnticipator`/`ContextAwarePromptRefiner`, filtro de nega├º├Áes em `AdversarialLoopCoordinator` e guarda comportamental de shell em `tool_security_guard.py` ainda dependem de heur├¡sticas l├®xicas/regex.
- **Solu├º├úo Proposta**: Expandir o dataset real com tracebacks (`pytest`/`mypy`/`ruff`), pares ferramenta/s├¡mbolo AST, eixos Red Team com nega├º├Áes e comandos shell seguros vs. destrutivos, migrando essas 4 frentes para infer├¬ncia calibrada via Sistema 1 ONNX.
- **Componentes Afetados**: `system_one/{router,dataset}.py`, `mcp/hub.py`, `orchestrator/{anticipator,adversarial}.py`, `prompt/refiner.py`, `quality/tool_security_guard.py`.
- **Complexidade**: M├®dia-Alta (M-L).

---

### ­ƒö╣ IMP-0051: Sistema 1 Onda 3 ÔÇö Roteamento de Skills (`DAILY`/`LIBRARY`), Filtro de Mutantes Equivalentes & Active Learning
- **Categoria**: `TRANSCENDENCE` | `EFFICIENCY` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-045`, `PR #52` ÔÇö merge `bbd5287`, branch `feat/IMP-0051-s1-wave3-skill-routing-and-active-learning`; 4 frentes + tools `skill_route`/`active_learning_report` + modos CLI)
- **Data**: `2026-12-01`
- **Problema**: Sele├º├úo de skills em `.agents/skills/` vs `.agents/skills-library/`, ranqueamento de pontos de muta├º├úo ├║teis em `MutationTestingEngine`, pontua├º├úo sem├óntica da Banca Simulada (`StaffMentorEngine`) e coleta de amostras com baixa confian├ºa (`confidence < 0.65`) ainda n├úo usam aprendizado incremental do Sistema 1.
- **Solu├º├úo Proposta**: Adicionar dataset e scoring Sistema 1 para roteamento top-k de skills, descarte de mutantes equivalentes, rubrica do `StaffMentorEngine` e loop de *active learning* via telemetria de baixa confian├ºa.
- **Componentes Afetados**: `quality/mutation.py`, `orchestrator/staff_mentor.py`, `eval/scorecard.py`, `telemetry/`, `system_one/`.
- **Complexidade**: M├®dia (M).

---

### ­ƒö╣ IMP-0052: Garantia de Ativa├º├úo em Runtime (Zero C├│digo de Prateleira)
- **Categoria**: `ARCHITECTURE` | `GOVERNANCE` | `ORCHESTRATION`
- **Status**: `VERIFIED` (Ref: `ADR-044`, `PR-CORP-053`, branch `feat/IMP-0052-runtime-reachability-audit`; `RuntimeReachabilityAudit` + 6 tools MCP ativas + gate no hook Stop + Invariante 9 dos 6 elos)
- **Data**: `2026-12-02`
- **Problema / Limita├º├úo Atual**: `CapabilityWiringAuditor` (`audit --wiring`) valida apenas elos est├íticos (`__all__`, presen├ºa em `tests/`, registro em `cli/parser.py`/`cli/main.py` e `PromptRefiner.DOMAIN_KEYWORDS`), sem verificar alcan├ºabilidade real no loop vivo do agente (`.agents/hooks.json`, `mcp/server.py` ativo e `.agents/workflows/`). Auditoria AST direta (excluindo re-exports de `__init__.py`) mostrou que **17 de 42 m├│dulos de dom├¡nio** est├úo fora do loop vivo (ex.: `orchestrator/swarm.py`, `orchestrator/graph.py`, `quality/gate.py`, `quality/mutation.py`, `telemetry/tracer.py`, `quality/storage_cleaner.py`, `mcp/{hub,client,circuit_breaker}.py`, `lora/*`, `system_one/{benchmark,dataset,outlines_engine,repo_extractor,trainer}.py`).
- **Solu├º├úo Proposta**:
  1. **Trava Mec├ónica no `CapabilityWiringAuditor` (`RuntimeReachabilityAudit`)**: exigir por an├ílise AST (sem contar `__init__.py` como ponte) que todo m├│dulo em `src/corporate_engineer/` (exceto `cli/`) seja alcan├º├ível a partir de `.agents/orchestration/hooks/*.py` (`LIVE_HOOK`), de `_TOOL_SPECS`/handlers ativos de `mcp/server.py` (`LIVE_MCP`, n├úo ocultos por `allow_mutations=False`), ou perten├ºa a uma allowlist expl├¡cita e justificada (`OFFLINE_TOOL`).
  2. **Ativa├º├úo dos M├│dulos ├Üteis no Loop Vivo**: expor `swarm_consensus` (`SwarmCoordinator` read-only), `mutation_test` (`MutationTestingEngine` sandboxed) e `pipeline_checkpoint` (`AutonomousEngineeringGraph`) no `CorporateEngineerMCPServer` + workflows (`/review`, `/preflight`, `/test-coverage`); conectar `QualityGateRunner` ao `session_turnover_gate.py`/MCP e instrumentar `hooks_runner.py` + `mcp/server.py` com `AgentTracer`.
  3. **Invariante 9 (6 Elos)**: atualizar `AGENTS.md`, `GEMINI.md` e `.agents/rules/corporate-quality-gate.md` para incluir o elo obrigat├│rio de disparo vivo (Hook / MCP / Workflow).
- **Componentes Afetados**: `quality/wiring_auditor.py`, `models.py`, `mcp/server.py`, `orchestrator/{swarm,graph,hooks_runner}.py`, `quality/{gate,mutation}.py`, `telemetry/tracer.py`, `.agents/{workflows/,rules/,orchestration/hooks/}`, `AGENTS.md`, `GEMINI.md`, `tests/`.
- **Complexidade**: M├®dia-Alta (M-L).
- **Pr├®-An├ílise Dial├®tica (2026-12-02)**: `dialectic` (`IMP-0052-RUNTIME-WIRING`, `HIGH`) -> `VERIFIED` (`confidence=0.98`, `CHAOS-001` baseline).
- **Pend├¬ncia para Retomada (Gate 1)**: Ô£à Resolvida em `2026-12-03` ÔÇö `IMP-0050` mergeado (`PR #50`, `d5f4804`) e destino dos m├│dulos definido: 6 promovidos ao loop vivo (`orchestrator/{graph,swarm}`, `quality/{gate,mutation}`, `telemetry/tracer`, `mcp/hub` + `system_one/{dataset,repo_extractor}` via tools `pipeline_checkpoint`, `swarm_consensus`, `quality_gate`, `mutation_plan`, `hub_prune_tools`, `dataset_extract`) e 8-9 em `DEFAULT_OFFLINE_TOOL_ALLOWLIST` (`lora/*`, `system_one/{trainer,benchmark,outlines_engine}`, `mcp/client`, `quality/storage_cleaner`; `mcp/circuit_breaker` tornou-se vivo via hub).

---

### ­ƒö╣ IMP-0054: Verifica├º├úo Honesta ÔÇö Red Team por Eixo com Evid├¬ncia, Su├¡te em Tiers & Eval Harness Calibrado (ADR-046)
- **Categoria**: `GOVERNANCE` | `QUALITY` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-046`, `PR-CORP-055`, [PR #53](https://github.com/jonatanciamarro/corporate-engineer/pull/53), branch `feat/IMP-0054-honest-verification-and-eval`; 3 frentes + tool `eval_holdout` + CLI `eval-holdout`)
- **Data**: `2026-12-04`
- **Problema / Limita├º├úo Atual**: (1) o Red Team atribu├¡a `confidence_score=0.98` fixo no veredito `VERIFIED` e s├│ atacava eixos cujo texto casasse regex ÔÇö autocertifica├º├úo do autor; (2) a su├¡te monol├¡tica rodava a 5% do timeout de 300s no `pre-push` local, barrando pushes; (3) os claims de acur├ícia do Sistema 1 (70% vs 42.5%) vinham de avalia├º├úo ad-hoc de 40 amostras, sem baseline de maioria, ECE ou relat├│rio reproduz├¡vel.
- **Solu├º├úo Proposta**:
  1. **Red Team por eixo obrigat├│rio**: veredito finito por `CONCURRENCY`/`FAULT_TOLERANCE`/`PRIVILEGE_MCP`/`NETWORK_TIMEOUTS`/`DATA_INTEGRITY` (`VULNERABLE`/`MITIGATED`/`NON_APPLICABLE`/`UNKNOWN`), confian├ºa derivada da cobertura (`0.2 ├ù eixos com veredito definitivo`), aviso `[SELF-CERTIFICATION RISK]` em cobertura fina, juiz independente injet├ível (`judge_engine`) e evid├¬ncia objetiva via `dialectic --evidence-from-git`.
  2. **Su├¡te em tiers**: marker `slow` aplicado por `tests/suite_tiers.py` aos 20 arquivos E2E/pipeline medidos; `QualityGateRunner.run_tests(marker=...)` + `audit --test-marker`; hook `pre-push` roda smoke (`-m "not slow"`) com `CORP_TEST_TIMEOUT=900`; CI ganha job espelho `slow-tier`.
  3. **Eval harness calibrado**: `eval/holdout.py` com accuracy por engine, baseline majority sempre presente, ECE em 10 bins (`CalibrationBin`), split congelado com SHA-256, skip estruturado de ONNX quando n├úo h├í pesos locais; CLI `eval-holdout [--engines ...] [--split ...]` persiste relat├│rio em `data/evals/` (git-ignored) e tool MCP read-only `eval_holdout`.
- **Componentes Afetados**: `orchestrator/adversarial.py`, `quality/gate.py`, `quality/git_hooks_installer.py`, `eval/holdout.py`, `cli/commands/evaluation.py`, `mcp/server.py`, `models.py`, `prompt/refiner.py`, `tests/{suite_tiers,conftest}.py`, `tests/test_{imp0054_honest_verification,holdout,evaluation}.py`, `.github/workflows/ci.yml`, `pyproject.toml`.
- **Complexidade**: M├®dia-Alta (M-L).
- **Evid├¬ncias (2026-12-06)**: smoke `348 passed in 85.33s`; su├¡te completa `547/547 PASS`; Ruff `0` (236 arquivos), Mypy `0` (132 arquivos), secrets `0`, `audit --wiring` + reachability estrito PASS (`45` m├│dulos: `24 LIVE_HOOK` + `13 LIVE_MCP` + `8 OFFLINE_TOOL`); eval no split congelado (40 casos): ONNX `42.5%` (ECE `0.608`) vs majority `30.0%` vs heur├¡stico `20.0%`.
- **Follow-up p├│s-merge (PR #53)**: `audit --strict` sem marker passou de 300s para `DEFAULT_FULL_SUITE_TIMEOUT_SECONDS = 900.0` (evita falso FAIL determin├¡stico, pois a su├¡te leva ~326s); o teste do hook `proactive_advisor` passou de `timeout=15` para `HOOK_TEST_TIMEOUT_SECONDS = 60.0` (medi├º├úo fria 5ÔÇô7s; estourava com pytest + audit em paralelo). TDD: `test_audit_strict_budget_covers_full_suite` + `test_hook_subprocess_budget_tolerates_cold_start`; documentado em `ADR-046 ┬º5`; verifica├º├úo final da corre├º├úo: `549/549 PASS` em `368.07s` e smoke `350/350` em `122.48s` ([PR #54](https://github.com/jonatanciamarro/corporate-engineer/pull/54)).
- **Pend├¬ncia para Retomada**: split ampliado do `RepoDatasetExtractor(max_commits=2000)` permanece opcional (o corpus versionado `all/train/val` j├í ├® parametriz├ível via `--split`), assim como denylist `CLI_ONLY` para m├│dulos novos.

### ?? IMP-0055: Plugin OpenCode como Raiz Adicional do Runtime Reachability Audit (Elimina Auto-Refer├¬ncia)

- **Status**: `VERIFIED` (Ref: `ADR-047 ┬º4.1`, `PR #57` ÔÇö merge `dee7d02`; `RuntimeReachabilityAudit` une hooks despachados por `.agents/hooks.json` e por `.opencode/plugins/corp-pipeline/index.js`)
- **Problema**: o audit tomava `hooks.json` como ├║nica raiz de hooks; como nenhum harness o consumia at├® o `ADR-047`, a prova de "c├│digo vivo" era auto-referente (um registro v├ílido s├│ se algu├®m o executa).
- **Solu├º├úo**: `_opencode_plugin_hook_names()` extrai os nomes despachados no plugin (regex `dispatch(<root>, "<hook>")`) e `_hook_roots()` usa a uni├úo com os do `hooks.json`. Hook vivo por qualquer um dos dois caminhos conta como `LIVE_HOOK`; hook sem nenhum despacho continua ├│rf├úo.
- **Componentes Afetados**: `quality/wiring_auditor.py` (`RuntimeReachabilityAudit.opencode_plugin_path`), `tests/test_runtime_reachability_audit.py`.
- **Complexidade**: Baixa (S).
- **Evid├¬ncias (2026-12-06)**: TDD `RED ÔåÆ GREEN` (`test_opencode_plugin_is_a_reachability_root` + `test_hook_without_any_dispatch_root_remains_orphan`); 12/12 nos dois arquivos alvo; reposit├│rio real `passed=True` (`45` m├│dulos: `24 LIVE_HOOK` + `13 LIVE_MCP` + `8 OFFLINE_TOOL`, zero CLI-only/├│rf├úos); Ruff `0`, Mypy `0`.

### ?? IMP-0056: Qualidade do Sistema 1 - Diagn├│stico Instrumentado (AUC/Matriz/Brier), Alinhamento Treino├ùAvalia├º├úo & Retreino Condicionado (ADR-048)

- **Status**: `VERIFIED` (Ref: `ADR-048`, `PR #58` ÔÇö merge `533b589`; [PLAN-IMP-0056](docs/plans/PLAN-IMP-0056-system-one-quality.md); Fases A+B aprovadas no Gate 1)
- **Problema**: o ONNX, motor padr├úo de decis├úo r├ípida do framework, marcava `42.5%` no holdout (`ADR-042` n├úo reproduzia 70%), com confian├ºa anti-correlacionada (bin `[0,0.1)` com 82% de acerto).
- **Solu├º├úo**: `EngineEvalStats` ganhou `tp/fp/tn/fn`, `roc_auc`, `brier_score` e `orientation_warning` (AUC<0.5); `EvalReport.excluded_non_applicable`; `run_default_evaluation` avalia risk engines e o baseline s├│ em casos respond├¡veis (`target in {None, risk_assessment}`). Causa-raiz: o holdout era multi-tarefa e o harness pontuava casos de commit/roteamento com a pergunta bin├íria de risco (teto te├│rico 50%).
- **Componentes Afetados**: `models.py` (`EngineEvalStats`, `EvalReport`), `eval/holdout.py`, `tests/test_holdout.py`.
- **Complexidade**: M├®dia (M).
- **Evid├¬ncias (2026-12-06)**: TDD `RED ÔåÆ GREEN` (AUC/Brier/matriz, sinal invertido e caos concorrente 8 threads); ONNX honesto no holdout `85%` (17/20, AUC `0.969`, ECE `0.596`) vs maioria `60%` vs heur├¡stica `40%`; valida├º├úo AUC `0.942` / `95.2%`.
- **Pend├¬ncia para Retomada**: calibra├º├úo Platt/isot├┤nica na valida├º├úo (ECE `0.596`) e eventual ajuste de threshold requerem nova aprova├º├úo expl├¡cita antes de mudar a sem├óntica viva.

---

### ­ƒö╣ IMP-0057: Comando Universal `/sysinit` & Wake-Up Real Multi-Harness (`ADR-050`)
- **Categoria**: `ORCHESTRATION` | `AUTOMATION` | `CAPABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-050`, `PR #60` ÔÇö merge `cc891bf`, `PR-CORP-057.md`, branch `feat/IMP-0057-universal-sysinit`)
- **Data de Descoberta**: 2026-12-06
- **Problema / Limita├º├úo Atual**: A inicializa├º├úo do framework depende de hooks passivos espec├¡ficos por harness (`.agents/hooks.json` para Antigravity, `.opencode/plugins/corp-pipeline/index.js` para OpenCode), que falham silenciosamente ap├│s rein├¡cios do servidor ou s├úo ignorados em outros harnesses (Claude Code, Codex, etc.). Al├®m disso, `session_start.py` apenas extrai texto da tabela do `state.md` sem sondar se `.venv`, ONNX, hooks e servidor MCP est├úo realmente operacionais.
- **Solu├º├úo Implementada**: `UniversalSysInitEngine` (`orchestrator/sysinit.py`) + DTOs `_FrozenDTO` (`SysInitProbeStatus`, `SysInitCheckResult`, `SysInitReport` em `models.py`) executando 6 sondas reais (`state_and_git`, `environment_doctor`, `onnx_nli_probe`, `mcp_stdio_handshake` com cleanup de ├írvore de processo em `finally` e detec├º├úo de cache stale, `fast_quality_gate`, `harness_adapters`); CLI `sysinit` (`cli/commands/sysinit.py`, `SAFE_LOCAL` `--fix` padr├úo), tool MCP read-only `sysinit_probe` (`fix=False`, `mutating=False`), dom├¡nio `sysinit` em `ContextAwarePromptRefiner`, exports `__all__`, e adaptadores `.agents/workflows/sysinit.md`, `.opencode/commands/sysinit.md`, `.claude/commands/sysinit.md`, `CLAUDE.md`, `AGENTS.md`, `GEMINI.md` + atualiza├º├úo de `workflow-registry.md`/`capability-registry.md`/`tool-registry.md`.
- **Componentes Afetados**: `.agents/workflows/sysinit.md`, `src/corporate_engineer/cli/commands/`, `src/corporate_engineer/mcp/server.py`, `src/corporate_engineer/quality/doctor.py`, `src/corporate_engineer/prompt/refiner.py`, `tests/`.
- **Complexidade**: M├®dia (M).

---

### ­ƒö╣ IMP-0058: Anti-Theater Reality Audit & Verificador Autom├ítico de Contrato Harness-Handler (Sprint 1)
- **Categoria**: `QUALITY` | `RELIABILITY` | `GOVERNANCE`
- **Status**: `VERIFIED` (Ref: `ADR-051`, `PR-CORP-058.md`, branch `feat/IMP-0058-anti-theater-sprint-1`; Pre-Flight 2026-12-09 verde: smoke 433 PASS, Ruff 0, Mypy 0, `audit --reality` PASS, `audit --wiring --strict` PASS)
- **Data de Descoberta**: 2026-12-06 (Auditado em 2026-12-08)
- **Problema / Limita├º├úo Atual**: `RuntimeReachabilityAudit` (`IMP-0052`/`IMP-0055`) comprova apenas alcan├ºabilidade AST (que um hook ou tool MCP importa/chama um m├│dulo), mas **n├úo garante entrega de efeito real no harness**. Auditoria direta identificou lacunas teatrais concretas:
  1. **Mismatch de payload no OpenCode plugin vs handlers Python**: `.opencode/plugins/corp-pipeline/index.js` enviava `{"tool": "write", "input": ...}` (corrigido em 2026-12-07 via `toHookPayload`), por├®m `MultiEdit` (`edits[]`) ainda passa texto vazio em OpenCode e `harness_hook.py` (Claude/Codex), e `.agents/hooks.json` n├úo cobre comandos shell/bash no Antigravity.
  2. **Fail-open, `Stop` consultivo e redund├óncia nos hooks**: `pre_tool_security_guard.py`, `harness_hook.py` e o plugin OpenCode fazem fail-open (`allow`/`null`) em erro/timeout; `session_turnover_gate.py` (`Stop`) sempre retorna `{}`/`exit 0`, n├úo checa sync de `state.md` nem branch sem push e escreve s├│ em `stderr` (descartado por `harness_hook.py`); `session_start.py` l├¬ m├®tricas antigas do `state.md` sem valida├º├úo; `hooks_runner.py` duplica trabalho (`Refiner`/`_pipeline_preview`) e silencia falhas no preview antes de truncar a 300 chars.
  3. **Auditoria de wiring permissiva & sandbox Windows**: `CapabilityWiringAuditor` aceita qualquer men├º├úo AST de nome como `has_test` e deixa `orphan_symbols` vazio; `test_storage_cleaner_rejects_symlinks_in_is_path_safe_and_clean_target` falha com `WinError 1314` e `test_agent_tracer_async_context_isolation` trava em `asyncio.run` no sandbox Windows.
- **Solu├º├úo Proposta (Sprint 1)**: Implementar o **Anti-Theater Reality Verifier** (`audit --reality`), fechar `MultiEdit` e pol├¡tica fail-closed nos hooks, transformar `session_turnover_gate.py` (`Stop`) e `session_start.py` em verificadores reais sem descarte de `stderr`, remover redund├óncia/silenciamento de `hooks_runner.py`, endurecer `CapabilityWiringAuditor` e proteger testes sens├¡veis a privil├®gio/IOCP do sandbox sem mascarar falhas reais.
- **Componentes Afetados**: `src/corporate_engineer/quality/tool_security_guard.py`, `src/corporate_engineer/quality/tool_auto_healer.py`, `.agents/orchestration/hooks/*`, `.opencode/plugins/corp-pipeline/index.js`, `.agents/hooks.json`, `src/corporate_engineer/orchestrator/hooks_runner.py`, `src/corporate_engineer/quality/wiring_auditor.py`, `src/corporate_engineer/cli/commands/quality.py`, `tests/`.
- **Complexidade**: M├®dia (M).

---

### ­ƒö╣ IMP-0059: Skill `o-que-voce-faria`, Subagente `frontier-staff-advisor` & Automa├º├úo nos Gates 1 e 2 (ADR-049)
- **Categoria**: `ORCHESTRATION` | `CAPABILITY` | `GOVERNANCE`
- **Status**: `VERIFIED` (Ref: `ADR-049`, `PR #59` ÔÇö merge `31acccd`, `PR-CORP-056.md`, branch `feat/IMP-0059-frontier-advisor-gates`)
- **Data de Descoberta**: 2026-12-06
- **Solu├º├úo Implementada**: Instalada skill `DAILY` `.agents/skills/o-que-voce-faria/` (`23 DAILY / 310 LIBRARY`), criado subagente `.agents/agents/frontier-staff-advisor.md`, implementado `FrontierStaffAdvisorEngine` (`orchestrator/frontier_advisor.py`) + DTOs `_FrozenDTO` em `models.py`, e acoplado automaticamente nos Gates 1 e 2 de `AutonomousEngineeringGraph`, `PreInvocation` (`ADV:`), `SwarmCoordinator`, MCP `frontier_advise`, CLI `gate-advise`, `ContextAwarePromptRefiner` e regras `corp-pipeline`.
- **Evid├¬ncias (2026-12-06)**: Pre-Flight `576/576 PASS`, Ruff `0` (`247`), Mypy `0` (`138`), `0` secrets, `audit --wiring` `59/59 PASS` + reachability `46` (`25 LIVE_HOOK + 13 LIVE_MCP + 8 OFFLINE_TOOL`).

---

### ­ƒö╣ IMP-0060: Dial├®tica Adversarial Real & Anti-Auto-Certifica├º├úo (Sprint 2)
- **Categoria**: `SECURITY` | `RELIABILITY` | `ORCHESTRATION`
- **Status**: `VERIFIED` (Ref: `ADR-055`, `PLAN-IMP-0060-adversarial-anti-self-certification.md`, branch `feat/IMP-0060-adversarial-anti-self-certification`; Pre-Flight 2026-12-09: smoke 467 PASS, Ruff 0, Mypy 0, `audit --reality` PASS, `audit --wiring --strict` PASS)
- **Data de Descoberta**: 2026-12-08
- **Problema / Limita├º├úo Atual**: `AdversarialLoopCoordinator` (`orchestrator/adversarial.py`) opera com `enable_semantic_judge=False` por padr├úo, usa `_THREAT_RULES` majoritariamente em portugu├¬s (planos em ingl├¬s caem em `UNKNOWN` e retornam `VERIFIED` com `confidence=0.0`), e `ArchitectureTranscender.transcend()` gera templates fixos com as mesmas palavras-chave buscadas por `re_verify()`, garantindo auto-certifica├º├úo determin├¡stica na itera├º├úo 1. Al├®m disso, `ChaosTestCase` cont├®m apenas texto descritivo sem execu├º├úo.
- **Solu├º├úo Proposta (Sprint 2)**: Regras bil├¡ngues (PT/EN) + an├ílise AST estrutural, ativa├º├úo padr├úo do juiz sem├óntico (`ONNXNLIDecisionEngine` quando dispon├¡vel com fallback expl├¡cito), separa├º├úo estrita entre proposta de hardening e or├ículo de re-verifica├º├úo, proibi├º├úo de `VERIFIED` com 5/5 `UNKNOWN`, e execu├º├úo/gera├º├úo verific├ível de `ChaosTestCase`.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/adversarial.py`, `src/corporate_engineer/models.py`, `src/corporate_engineer/cli/commands/orchestrator.py`, `src/corporate_engineer/mcp/server.py`, `tests/`.
- **Complexidade**: M├®dia (M).

---

### ­ƒö╣ IMP-0061: Swarm Real & MCP Hub Conectado sem Stubs (Sprint 3)
- **Categoria**: `ARCHITECTURE` | `CAPABILITY` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-056`, `PLAN-IMP-0061-swarm-real-mcp-hub.md`, branch `feat/IMP-0061-swarm-real-mcp-hub`; Pre-Flight 2026-12-09: smoke 481 PASS, Ruff 0, Mypy 0, `audit --reality` PASS, `audit --wiring --strict` PASS)
- **Data de Descoberta**: 2026-12-08
- **Problema / Limita├º├úo Atual**: `MCPEnterpriseHub.load_config()` (`mcp/hub.py`) registra `_default_handler` stub (`{"status": "ok"}`) sem conectar `StdioMCPClient` ou `RemoteMCPSSEClient`. No `SwarmCoordinator` (`orchestrator/swarm.py`), `role_executor=None` faz pap├®is centrais (`tdd-guide`, `build-error-resolver`, `refactor-cleaner`) retornarem `SKIPPED`, 5 de 6 analisadores determin├¡sticos ignoram `prompt` e o hub do swarm come├ºa vazio.
- **Solu├º├úo Proposta (Sprint 3)**: Conectar transportes reais (stdio/SSE/in-process) no `MCPEnterpriseHub` (falhando explicitamente sem transporte v├ílido em vez de retornar stub `ok`), respeitar escopo do `prompt` nos analisadores do `SwarmCoordinator`, habilitar `role_executor` real plug├ível e expor transpar├¬ncia entre `AGENT_EXECUTED`, `STATIC_PROXY` e `SKIPPED` no consenso.
- **Componentes Afetados**: `src/corporate_engineer/mcp/hub.py`, `src/corporate_engineer/mcp/client.py`, `src/corporate_engineer/orchestrator/swarm.py`, `src/corporate_engineer/models.py`, `src/corporate_engineer/cli/commands/orchestrator.py`, `tests/`.
- **Complexidade**: Alta (L).

---

### ­ƒö╣ IMP-0062: Orquestrador Principal Honesto & Loop Real de Execu├º├úo (Sprint 4)
- **Categoria**: `ARCHITECTURE` | `ORCHESTRATION` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-057`, `PLAN-IMP-0062-honest-orchestrator-loop.md`, branch `feat/IMP-0062-honest-orchestrator-loop`; Pre-Flight 2026-12-10: smoke 493 PASS, Ruff 0, Mypy 0, `audit --reality` PASS, `audit --wiring --strict` PASS)
- **Data de Descoberta**: 2026-12-08
- **Problema / Limita├º├úo Atual**: `AutonomousEngineeringGraph` (`orchestrator/graph.py`) auto-aprova Gates 1 e 2 quando `gate_handler=None` (ignorando at├® `DENY` do `FrontierStaffAdvisor`), `step_tdd()` apenas registra string em `test_files` sem rodar teste RED, `dry_run=True` + `strict_audit=False` retorna `status="SUCCESS"` cosm├®tico, n├úo existe retry real `AUDIT -> IMPLEMENT` apesar do diagrama FSM, e `execute_step()`/`ExecutionGraph` permanecem stubs/mortos.
- **Solu├º├úo Proposta (Sprint 4)**: Tornar Gates 1/2 fail-closed por padr├úo (exigindo handler ou `--auto-approve-gates` expl├¡cito), executar valida├º├úo RED real no `step_tdd()`, retornar `DRY_RUN_SIMULATED` expl├¡cito em `dry_run`, implementar retry `AUDIT -> IMPLEMENT` (teto 3 tentativas) e eliminar/substituir stubs mortos (`execute_step`, `ExecutionGraph`).
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/graph.py`, `src/corporate_engineer/models.py`, `src/corporate_engineer/cli/commands/orchestrator.py`, `src/corporate_engineer/mcp/server.py`, `tests/`.
- **Complexidade**: Alta (L).

---

### ­ƒö╣ IMP-0063: Acelera├º├úo da Su├¡te Pytest sem Perda de Qualidade (ADR-052)
- **Categoria**: `EFFICIENCY` | `OPTIMIZATION` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-052`, `PR-CORP-059.md`, `PR #66` / merge `4f16554`, branch `feat/IMP-0060-test-suite-acceleration`)
- **Data de Descoberta**: 2026-12-06
- **Problema / Limita├º├úo Atual**: A su├¡te integral havia atingido `657.99s` (`587` testes) e o smoke `102.60s` (`379` testes), com `95.7%` do custo de `run_pipeline()` preso em recargas e chamadas redundantes do modelo ONNX DeBERTa em CPU, al├®m de `rglob` n├úo-podado percorrendo `.venv/`, grava├º├úo `O(N^2)` do cache AST, aus├¬ncia de paralelismo e sub-sandboxes sem calibra├º├úo de tier.
- **Solu├º├úo Implementada**: Cache em processo thread-safe (`threading.RLock`) em `ONNXNLIDecisionEngine` com invalida├º├úo por path resolvido/`size`/`mtime_ns`/identidade de loader + kill-switch `CORP_DISABLE_ONNX_CACHE` + `clear_onnx_runtime_cache()` exportada e limite de `1` thread intra/inter-op sob `pytest-xdist`; elimina├º├úo da dupla chamada `refiner.refine()` em `graph.py` via `anticipate_with_spec()` e inje├º├úo `self._router`; `os.walk` podado em `scorecard.py`, `impact.py` e `fixer.py`; escrita at├┤mica + batch + isolamento `PYTEST_XDIST_WORKER` em `CachedASTCodebaseIndexer`; sufixo ├║nico em `persist_eval_report()`; `pytest-xdist` em `pyproject.toml`/`gate.py`/`audit --workers`/`pre-push`/`ci.yml`; recalibra├º├úo de `tests/suite_tiers.py` + can├írios ONNX reais 100% preservados.
- **Evid├¬ncias (`2026-12-08`)**: Smoke `-m "not slow" -n auto --dist loadgroup` caiu de `102.60s` (`379`) / `103.63s` (`405/407`) ÔåÆ **`30.17s`** (`44.88s` cold, **`424/424 PASS`**); Su├¡te completa p├│s-merge (`c66740b`) com `--cov=src` (`87%`) caiu de `657.99s` (`587` sem cov) ÔåÆ **`201.27s`** (`644/644 PASS`); Ruff `0` (`268`), Mypy Win/Linux `0` (`146`/`75`), secrets `0`, `audit --wiring --strict` (`62/62` wiring, `48/48` reachability) em [PR-CORP-059](docs/pull_requests/PR-CORP-059.md) e `state.md`.
### ­ƒö╣ IMP-0064: PhaseContractAuditor ÔÇö Contrato Execut├ível de Ordem de Fases & Pr├®-Condi├º├Áes de Gate
- **Categoria**: `QUALITY` | `GOVERNANCE` | `RELIABILITY`
- **Status**: `VERIFIED` ([ADR-054](docs/adr/ADR-054-phase-contract-auditor.md))
- **Data de Descoberta**: 2026-12-09
- **Problema / Limita├º├úo Atual**: A ordem da Fase 0 (`refiner -> contexto -> o-que-voce-faria`), a sequ├¬ncia `o-q-v-f -> mentor` e as pr├®-condi├º├Áes de Gate (ex.: Gate 2 s├│ depois de `audit_passed`) viviam apenas em prosa e testes pontuais. Reordena├º├Áes ou regress├Áes silenciosas (como o Gate 2 avaliado antes da auditoria) passavam pelos port├Áes verdes.
- **Solu├º├úo Proposta**: Criar em `quality/` o `PhaseContractAuditor` com (1) contrato declarativo `PHASE_CONTRACTS` (fase ÔåÆ ordem obrigat├│ria de motores + pr├®-condi├º├Áes proibidas), (2) `PhaseEventRecorder` em `ContextVar`/spans do `AgentTracer` gravando `(fase, motor, sequ├¬ncia)`, (3) auditoria `audit --phases` e tool MCP read-only `phase_contract`, e (4) teste CI gen├®rico que falha em qualquer viola├º├úo de contrato. Requer os 6 elos de auto-wiring (contrato Pydantic, `__all__`, subparser, refiner, wiring audit e disparo vivo em hook/MCP).
- **Componentes Afetados**: `src/corporate_engineer/quality/`, `src/corporate_engineer/orchestrator/{anticipator,graph,hooks_runner}.py`, `src/corporate_engineer/models.py`, `src/corporate_engineer/cli/commands/quality.py`, `src/corporate_engineer/mcp/server.py`, `.agents/orchestration/`, `tests/`.
- **Evid├¬ncia**: `tests/test_phase_contract_auditor.py` (10 testes), smoke **451 passed**, Ruff `0`, Mypy `0`, `audit --wiring --strict` PASS (`phase_contract` em `connected_modules`), MCP com 22 tools read-only.
- **Complexidade**: M├®dia (M).

### ­ƒö╣ IMP-0065: Auto-Pipeline Enforcement ÔÇö Contratos Execut├íveis para Fases, Gates e Registros
- **Categoria**: `GOVERNANCE` | `ORCHESTRATION` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-058`, `PLAN-IMP-0065-auto-pipeline-enforcement.md`, branch `feat/IMP-0065-auto-pipeline-enforcement`; Pre-Flight 2026-12-10: smoke 509 PASS, full 732 PASS, Ruff 0, Mypy 0, `audit --reality` PASS, `audit --wiring --strict` PASS)
- **Data de Descoberta**: 2026-12-09
- **Problema / Limita├º├úo Atual**: O protocolo Corp-Pipeline (`Fase 0 -> 1 -> 1.5 -> 1.6 -> 1.7 -> Gate 1 -> TDD -> Pre-Flight -> Gate 2 -> PR`) depende de o agente "lembrar" das skills no contexto. `grill-me_v2`, `plan_v2`, gera├º├úo de ADR, decis├úo de Gates, TDD e abertura de PR n├úo t├¬m contrato execut├ível; o `PhaseContractAuditor` audita a ordem, mas n├úo dirige nem bloqueia. Nesta sess├úo isso j├í produziu: commit em branch errada, colis├úo de numera├º├úo de ADR, registro de integra├º├úo mentindo (`StdioMCPClient` inexistente) e `state.md` defasado.
- **Solu├º├úo Proposta (recorte inicial aprovado)**:
  1. Bloquear commit em `main`/`master` e exigir branch `feat|fix|docs|perf|.../<slug>` (pre-commit).
  2. Validar Conventional Commits (commit-msg).
  3. Exigir `docs/pull_requests/PR-CORP-*.md` atualizado e branch pushada antes de `gh pr create` (pre-push / `pr_automator`).
  4. `Stop` bloqueia quando `state.md` divergir da branch ou as m├®tricas forem mais antigas que o ├║ltimo commit.
  5. `audit --docs`: numera├º├úo ├║nica de ADR, se├º├Áes obrigat├│rias, status `Proposto -> Aceito` ap├│s Gate, e registros (`.agents/orchestration/`) validados contra o AST real.
  6. Reachability de `.agents`: toda skill `DAILY`, subagente e comando referenciado por workflow/hook/CLI.
- **Componentes Afetados**: `.agents/orchestration/hooks/`, `src/corporate_engineer/quality/`, `src/corporate_engineer/cli/commands/quality.py`, `src/corporate_engineer/mcp/server.py`, `src/corporate_engineer/orchestrator/graph.py`, `models.py`, `tests/`.
- **Complexidade**: Alta (L).

### ­ƒö╣ IMP-0066: Dial├®tica Orientada a Evid├¬ncia (proposta)
- **Categoria**: `SECURITY` | `RELIABILITY` | `ORCHESTRATION`
- **Status**: `VERIFIED` (Ref: `ADR-059`, `PLAN-IMP-0066-evidence-driven-dialectic.md`, `PR #75`, branch `feat/IMP-0066-evidence-driven-dialectic`; Pre-Flight 2026-12-10: smoke 525 PASS, full 748 PASS, Ruff 0, Mypy 0, `audit --reality` PASS, `audit --wiring --strict` PASS)
- **Problema / Limita├º├úo Atual**: `ArchitectureTranscender.transcend()` usa um dicion├írio fixo de templates e o `re_verify()` valida o texto da pr├│pria proposta; a rodada 2 repete os mesmos templates sem evid├¬ncia nova, tornando o loop 1.6ÔåÆ1.7 determin├¡stico e incapaz de convergir de forma honesta.
- **Solu├º├úo Proposta**: hardening como prova execut├ível (teste RED/AST por vulnerabilidade), or├ículo baseado em artefatos (resultado de teste, AST do diff, git), grafo de evid├¬ncia tipado, curto-circuito quando n├úo h├í evid├¬ncia nova e juiz NLI apenas como filtro de falso positivo (nunca elevando para `VERIFIED`).
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/adversarial.py`, `src/corporate_engineer/models.py`, `src/corporate_engineer/mcp/server.py`, `src/corporate_engineer/cli/commands/orchestrator.py`, `tests/`.
- **Complexidade**: Alta (L).

### ­ƒö╣ IMP-0067: Swarm Ativo nos Gates (proposta)
- **Categoria**: `ORCHESTRATION` | `CAPABILITY` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-060`, `PLAN-IMP-0067-swarm-active-gates-ecc.md`, `PR #76` / merge `944697a`, branch `feat/IMP-0067-swarm-active-gates-ecc`; Pre-Flight 2026-12-10: full 761 PASS, Ruff 0, Mypy 0, `audit --wiring --strict` PASS)
- **Problema / Limita├º├úo Atual**: o `SwarmCoordinator` s├│ ├® instanciado pela CLI `swarm` e pela tool MCP `swarm_consensus`; nunca participa do pipeline principal, ent├úo o usu├írio jamais o v├¬ ativo.
- **Solu├º├úo Proposta**: nos Gates 1/2, executar fan-out multi-perspectiva (architect, security-reviewer, tdd-guide) com `role_executor` real, anexando o consenso ao advisory do Gate; papel `SKIPPED` nunca aprova. Expor no relat├│rio de execu├º├úo.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/graph.py`, `src/corporate_engineer/orchestrator/swarm.py`, `src/corporate_engineer/models.py`, `tests/`.
- **Complexidade**: M├®dia (M).

### ­ƒö╣ IMP-0068: Conte├║do Contextual do Staff Mentor (proposta)
- **Categoria**: `CAPABILITY` | `QUALITY`
- **Status**: `VERIFIED` (Ref: `ADR-038`, [PR #100](https://github.com/jonatanciamarro/corporate-engineer/pull/100) / merge `8e7b077`; analogia/dicas/quiz derivadas do AST do alvo via `_scan_target_facts`, com `context_source` rotulando `ast` vs `template`; Pre-Flight 2026-12-12: `audit --strict` PASS [807 coletados], Ruff `0`, Mypy `0` [184], secrets `0`, wiring **PASS**)
- **Problema / Limita├º├úo Atual**: os briefs do `StaffMentorEngine` repetem a mesma analogia, dicas e banca independentemente do t├│pico, aparentando template.
- **Solu├º├úo Proposta**: derivar analogia, dicas e quiz do dom├¡nio detectado, do AST do alvo e do risco; template apenas como fallback expl├¡cito e rotulado.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/staff_mentor.py`, `src/corporate_engineer/models.py`, `tests/`.
- **Complexidade**: M├®dia (M).

---

### ­ƒö╣ IMP-0069: Or├ºamento Estrutural com Ratchet (`ruff` C901/PLR + verificador AST no Quality Gate)
- **Categoria**: `QUALITY` | `GOVERNANCE`
- **Status**: `VERIFIED` (Ref: `ADR-061`, [PR #78](https://github.com/jonatanciamarro/corporate-engineer/pull/78) / merge `09d997c`; Pre-Flight 2026-12-11: full **772 passed**, Ruff `0`, Mypy `0` [158], secrets `0`, wiring strict **PASS**, reachability `51` m├│dulos `0` ├│rf├úos, `audit --structure` **PASS**)
- **Data de Descoberta**: 2026-12-10
- **Problema / Limita├º├úo Atual**: o `pyproject.toml` n├úo imp├Áe teto de complexidade, tamanho de fun├º├úo ou n├║mero de m├®todos. Hoje h├í arquivos de 1.299ÔÇô1.672 LOC, classes com 43 m├®todos e fun├º├Áes de 557 LOC, e nada impede que cres├ºam.
- **Solu├º├úo Proposta**: ativar `mccabe` (`C901 max-complexity=10`) e `pylint` (`PLR0915=60`, `PLR0912=12`, `PLR0904=20`) no ruff e adicionar um verificador AST ao `QualityGateRunner` (arquivo FAIL > 800 LOC, fun├º├úo FAIL > 120 LOC, classe FAIL > 15 m├®todos) com DTOs `StructuralBudgetViolation`/`StructuralBudgetReport`, baseline em `.agents/orchestration/structural-budget-baseline.json` (ratchet) e regra "arquivo no baseline n├úo pode crescer".
- **Benef├¡cios Esperados**: conten├º├úo mec├ónica da degrada├º├úo estrutural; c├│digo novo j├í nasce dentro do teto sem for├ºar um big-bang.
- **Componentes Afetados**: `pyproject.toml`, `src/corporate_engineer/quality/gate.py`, `src/corporate_engineer/models.py`, `src/corporate_engineer/cli/commands/quality.py`, `src/corporate_engineer/mcp/server.py`, `src/corporate_engineer/prompt/refiner.py`, `tests/`.
- **Complexidade**: M├®dia-Alta (M-L).
- **Riscos**: baseline mascarar piora em arquivos j├í acima do teto (mitigado pela regra de n├úo-crescimento); falsos positivos de complexidade em dispatch leg├¡timo (calibrar no primeiro ciclo).
- **Crit├®rios de Aceite**: `audit --structure` retorna `passed=False` para viola├º├úo nova e `passed=True` para o baseline; tool MCP read-only `structure_audit`; dom├¡nio `quality` no refiner; 6 elos conectados (ou `OFFLINE_TOOL` justificado); TDD com REDÔåÆGREEN em `tests/`.

---

### ­ƒö╣ IMP-0070: Decomposi├º├úo do `orchestrator/graph.py` (fases de `run_pipeline` em step executors)
- **Categoria**: `MAINTAINABILITY` | `ARCHITECTURE`
- **Status**: `VERIFIED` (Ref: `ADR-061`, [PR #80](https://github.com/jonatanciamarro/corporate-engineer/pull/80) / merge `f836ac4` + [PR #82](https://github.com/jonatanciamarro/corporate-engineer/pull/82) / merge `72251b4`; entrega parcial: caracteriza├º├úo golden + fases TDD/Gate 1/Gate 2/DELIVER em `graph_phases.py`, `run_pipeline` 557ÔåÆ**67 LOC** nas ondas 2-3 (meta Ôëñ80 do ADR-061 atingida). Pre-Flight 2026-12-12: `audit --strict` PASS, Ruff `0`, Mypy `0` [161], secrets `0`, wiring **PASS**)
- **Data de Descoberta**: 2026-12-10
- **Problema / Limita├º├úo Atual**: `AutonomousEngineeringGraph` tem 1.324 LOC e 31 m├®todos, e `run_pipeline` concentra 557 LOC numa ├║nica fun├º├úo misturando orquestra├º├úo, checkpoints, retry e telemetria. ├ë o maior god object + god function do repo.
- **Solu├º├úo Proposta**: extrair as fases de `run_pipeline` em step executors que reutilizam os m├®todos `step_*` j├í existentes, mantendo a ordem de efeitos colaterais (checkpoint/rollback) e a FSM `PIPELINE_PHASES`/`PIPELINE_TRANSITIONS`. Meta: `run_pipeline` Ôëñ 80 LOC, classe Ôëñ 15 m├®todos, arquivo Ôëñ 800 LOC.
- **Benef├¡cios Esperados**: pipeline test├ível por fase; menor blast radius de mudan├ºas no loop principal; leitura acion├ível do fluxo.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/graph.py`, `tests/`.
- **Complexidade**: Alta (L).
- **Riscos**: mudar silenciosamente a ordem de checkpoint/rollback (o pior modo de falha); mitigado por golden transcripts e Chaos Matrix antes/depois.
- **Crit├®rios de Aceite**: golden transcripts de `RunExecutionReport`/`TraceReport` id├¬nticos nas fases; FSM Mermaid inalterada; su├¡te completa verde; budget estrutural verde.

---

### ­ƒö╣ IMP-0071: Decomposi├º├úo do `mcp/server.py` (registry de handlers por dom├¡nio)
- **Categoria**: `MAINTAINABILITY` | `ARCHITECTURE` | `SECURITY`
- **Status**: `VERIFIED` (Ref: `ADR-061`, [PR #86](https://github.com/jonatanciamarro/corporate-engineer/pull/86) / merge `e318cb6`; `mcp/server.py` 1390ÔåÆ436 LOC, specs em `mcp/tool_specs.py` e handlers por dom├¡nio em `mcp/tool_handlers.py`; n├║cleo de protocolo/dispatch/confinamento preservado com cat├ílogo id├¬ntico. Pre-Flight 2026-12-12: `audit --strict` PASS, Ruff `0`, Mypy `0` [164], secrets `0`, wiring **PASS**)
- **Data de Descoberta**: 2026-12-10
- **Problema / Limita├º├úo Atual**: `CorporateEngineerMCPServer` tem 43 m├®todos e 27 imports internos: protocolo JSON-RPC, dispatch, valida├º├úo de envelope e todos os `_tool_*` de dom├¡nio num ├║nico objeto. ├ë a fronteira de confian├ºa do sistema e a maior superf├¡cie de dispatch.
- **Solu├º├úo Proposta**: mover os `_tool_*` para um registry por dom├¡nio (quality, orchestrator, system_one, eval, rag, telemetry), mantendo no n├║cleo apenas protocolo, dispatch e confinamento de path. Meta: n├║cleo Ôëñ 300 LOC e Ôëñ 10 imports internos; paridade do cat├ílogo verificada por contract test.
- **Benef├¡cios Esperados**: cada tool test├ível isoladamente; menos colis├úo de imports; menor risco de uma tool nova quebrar o protocolo.
- **Componentes Afetados**: `src/corporate_engineer/mcp/server.py`, `src/corporate_engineer/mcp/`, `tests/`.
- **Complexidade**: Alta (L).
- **Riscos**: quebra do cat├ílogo/contrato JSON-RPC exposto ao harness (mitigado por contract test de `get_capabilities()` antes/depois).
- **Crit├®rios de Aceite**: cat├ílogo de tools id├¬ntico (contagem e nomes); envelope/dispatch validados; alcance de runtime preservado (`LIVE_MCP`); su├¡te verde.

---

### ­ƒö╣ IMP-0072: Decomposi├º├úo do `models.py` em pacote `models/` por dom├¡nio (re-export retrocompat├¡vel)
- **Categoria**: `ARCHITECTURE` | `MAINTAINABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-061`, [PR #88](https://github.com/jonatanciamarro/corporate-engineer/pull/88) / merge `c63ade6`; `models.py` 1549 LOC ÔåÆ pacote `models/` com 10 dom├¡nios, maior subm├│dulo 459 LOC, superf├¡cie p├║blica congelada por golden [122 nomes]. Pre-Flight 2026-12-12: `audit --strict` PASS [785 coletados], Ruff `0`, Mypy `0` [175], secrets `0`, wiring **PASS**, reachability `64` m├│dulos `0` ├│rf├úos)
- **Data de Descoberta**: 2026-12-10
- **Problema / Limita├º├úo Atual**: 1.492 LOC e 117 classes DTO num ├║nico m├│dulo importado por 48 m├│dulos. Qualquer extens├úo de DTO mexe no arquivo de maior fan-in do repo (god module kernel).
- **Solu├º├úo Proposta**: criar o pacote `models/` com subm├│dulos por dom├¡nio (`orchestration`, `mcp`, `system_one`, `quality`, `telemetry`, `lora`, `eval`) e re-export integral no `__init__.py`, preservando todos os imports existentes (`from corporate_engineer.models import X`).
- **Benef├¡cios Esperados**: menores conflitos de merge e blast radius de mudan├ºa; localiza├º├úo por dom├¡nio; sem quebra de importadores.
- **Componentes Afetados**: `src/corporate_engineer/models.py` ÔåÆ `src/corporate_engineer/models/`, `tests/`.
- **Complexidade**: M├®dia-Alta (M-L).
- **Riscos**: ciclo de import entre subm├│dulos ou perda de s├¡mbolo no re-export (mitigado por teste que compara `__all__` e `dir()` antes/depois).
- **Crit├®rios de Aceite**: conjunto de s├¡mbolos p├║blicos id├¬ntico ao atual; zero ciclo de import; `RuntimeReachabilityAudit` sem ├│rf├úos; su├¡te verde.

---

### ­ƒö╣ IMP-0073: Decomposi├º├úo do `adversarial.py` (est├ígios) e do `nli_engine.py` (runtime ONNX ├ù decis├úo)
- **Categoria**: `MAINTAINABILITY` | `ARCHITECTURE`
- **Status**: `VERIFIED` (Ref: `ADR-061`, [PR #92](https://github.com/jonatanciamarro/corporate-engineer/pull/92) / merge `6478e21`; ambas as metades entregues: `adversarial.py` ÔåÆ 4 m├│dulos por est├ígio + fachada e `nli_engine.py` 988ÔåÆ522 + `nli_runtime.py` 515 com runtime ONNX em mixin. Pre-Flight 2026-12-12: `audit --strict` PASS [791 coletados], Ruff `0`, Mypy `0` [181], secrets `0`, wiring **PASS**, reachability `68` m├│dulos `0` ├│rf├úos)
- **Data de Descoberta**: 2026-12-10
- **Problema / Limita├º├úo Atual**: `orchestrator/adversarial.py` tem 1.672 LOC com regras/AST, red team, transcend├¬ncia, coordena├º├úo dial├®tica e Chaos Matrix no mesmo arquivo; `system_one/nli_engine.py` tem 28 m├®todos misturando sess├úo/cache/feed ONNX com l├│gica de decis├úo.
- **Solu├º├úo Proposta**: dividir o adversarial em 3 m├│dulos por est├ígio (regras/AST, red team, coordena├º├úo/chaos) mantendo os exports atuais; separar o runtime ONNX (sess├úo, cache, feed dict) da camada de decis├úo no NLI. Meta: nenhum arquivo > 800 LOC.
- **Benef├¡cios Esperados**: m├│dulos com responsabilidade ├║nica; testes de decis├úo independentes do runtime ONNX; menor tempo de leitura.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/adversarial.py`, `src/corporate_engineer/system_one/nli_engine.py`, `tests/`.
- **Complexidade**: M├®dia-Alta (M-L).
- **Riscos**: quebra de imports internos (mitigado por re-export nos m├│dulos originais); regress├úo no probe RED/GREEN.
- **Crit├®rios de Aceite**: imports existentes preservados; probes da dial├®tica e su├¡te `tests/test_evidence_driven_dialectic.py` verdes; budget estrutural verde.

---

### ­ƒö╣ IMP-0074: Rigor Estat├¡stico do Holdout do Sistema 1 (bootstrap CI, McNemar exato, `SealVerdict`) (`ADR-062`)
- **Categoria**: `QUALITY` | `EVALUATION`
- **Status**: `VERIFIED` (Ref: `ADR-062`, [PR #94](https://github.com/jonatanciamarro/corporate-engineer/pull/94) / merge `ca06a85`; Pre-Flight 2026-12-12: `audit --strict` PASS [798 coletados], Ruff `0`, Mypy `0` [182], secrets `0`, wiring **PASS**)
- **Data de Descoberta**: 2026-12-12
- **Problema / Limita├º├úo Atual**: o holdout congelado (n=20 respond├¡veis) reportava s├│ o ponto de acur├ícia: sem intervalo de confian├ºa, sem teste pareado e com o selo de 70% do `ADR-042` declarado sem incerteza (ONNX 85% vs maioria 60% ÔåÆ p=0.179, n├úo significativo). O `state.md` ainda citava os n├║meros pr├®-`ADR-048` (`42.5%` vs `30%`).
- **Solu├º├úo Proposta**: `PairedComparison` + `SealVerdict` como DTOs aditivos; `EngineEvalStats.accuracy_ci_low/high` (bootstrap percentil com seed fixa) e `EvalReport.comparisons/seal`; McNemar exato bilateral (stdlib) de cada engine contra `majority_baseline`; veredito conservador do selo (`ci_low > target`).
- **Benef├¡cios Esperados**: claims do Sistema 1 passam a ter incerteza e signific├óncia expl├¡citas; regress├úo vira teste pareado determin├¡stico.
- **Componentes Afetados**: `src/corporate_engineer/models/eval.py`, `src/corporate_engineer/eval/holdout.py`, `src/corporate_engineer/cli/commands/evaluation.py`, `tests/`.
- **Complexidade**: M├®dia (M).
- **Riscos**: bootstrap sens├¡vel a seed/itera├º├Áes (fixados e testados); n=20 continua pequeno (o veredito diz "n├úo" honestamente).
- **Crit├®rios de Aceite**: CI determin├¡stico e coerente; McNemar exato conferido contra tabela binomial; `SealVerdict` distingue claimed de suportado; DTOs retrocompat├¡veis; split congelado e threshold inalterados.

---

### ­ƒö╣ IMP-0075: Split v2 selado do holdout do Sistema 1 (corpus maior com caveat de contamina├º├úo) (`ADR-062 ┬º8`)
- **Categoria**: `QUALITY` | `EVALUATION`
- **Status**: `VERIFIED` (Ref: `ADR-062 ┬º8`, [PR #96](https://github.com/jonatanciamarro/corporate-engineer/pull/96) / merge `a54b743`; Pre-Flight 2026-12-12: `audit --strict` PASS [803 coletados], Ruff `0`, Mypy `0` [182], secrets `0`, wiring **PASS**)
- **Data de Descoberta**: 2026-12-12
- **Problema / Limita├º├úo Atual**: n=20 respond├¡veis no v1 deixava o CI largo (`[70%, 100%]`) e o McNemar ONNX├ùmaioria n├úo significativo (`p=0.179`) ÔÇö d├║vida de poder estat├¡stico, n├úo de sinal.
- **Solu├º├úo Proposta**: `test_v2.jsonl` = `val`+`test` deduplicados (84 casos, 41 respond├¡veis) com manifest selado (SHA-256, hashes das fontes, `v1_frozen_sha256`, caveat de contamina├º├úo) e teste-guarda que falha se o corpus ou o v1 drifarem.
- **Benef├¡cios Esperados**: medir ONNX vs maioria com poder real: `90.2%` `[80%, 98%]` vs `51.2%`, McNemar `p=0.0001` significativo, selo de 70% estatisticamente suportado.
- **Componentes Afetados**: `data/repo_splits/`, `tests/test_split_v2_manifest.py`, `docs/adr/ADR-062`.
- **Complexidade**: Baixa-M├®dia (S-M).
- **Riscos**: `val` pode ter informado sele├º├úo/calibra├º├úo (`ADR-048`) ÔÇö mitigado pelo caveat expl├¡cito e pela preserva├º├úo do v1 como holdout compar├ível.
- **Crit├®rios de Aceite**: v2 selado e est├ível; v1 intocado; v2 Ôèç v1; caveat declarado; harness roda no v2 com baseline de maioria.

---

### ­ƒö╣ IMP-0076: Calibra├º├úo/Threshold do Sistema 1 -- Reavalia├º├úo com Evid├¬ncia (`ADR-063`)
- **Categoria**: `QUALITY` | `EVALUATION`
- **Status**: `VERIFIED` (Ref: `ADR-063`, [PR #98](https://github.com/jonatanciamarro/corporate-engineer/pull/98) / merge `3fe384b`; Pre-Flight 2026-12-12: `audit --strict` PASS [803 coletados], Ruff `0`, Mypy `0` [182], secrets `0`, wiring **PASS**)
- **Data de Descoberta**: 2026-12-12
- **Problema / Limita├º├úo Atual**: `ADR-048 ┬º7` avaliou calibra├º├úo com `n=21` e deixou threshold pendente de aprova├º├úo; com o v2 (`n=41`, ECE `0.076`) a decis├úo podia ser reavaliada com poder real.
- **Solu├º├úo Proposta**: experimento determin├¡stico (5-fold CV) comparando probabilidade bruta, Platt e isot├┤nica em ECE/Brier/log-loss/AUC, mais varredura de threshold; decis├úo registrada em ADR.
- **Resultado**: bruto vence todas as proper scoring rules no v2 (ECE `0.076`, Brier `0.092`, log-loss `0.292`, AUC `0.941`); Platt/isot├┤nica pioram out-of-fold; `t=0.5` ├® o ├│timo de accuracy (`0.902`). **Decis├úo: n├úo alterar.**
- **Benef├¡cios Esperados**: fecha a pend├¬ncia de calibra├º├úo/threshold com evid├¬ncia em duas amostras; zero risco na sem├óntica viva.
- **Componentes Afetados**: `docs/adr/ADR-063`, `state.md`, backlog (nenhum c├│digo).
- **Complexidade**: Baixa (S).
- **Riscos**: ECE do v1 (`0.148`) permanece; revisitar se houver retreino.
- **Crit├®rios de Aceite**: decis├úo documentada com n├║meros reproduz├¡veis; modelo/threshold inalterados; sem regress├úo na su├¡te.

---

### ­ƒö╣ IMP-0077: Limpeza de artefatos ONNX residuais do Sistema 1 (`ADR-062 ┬º6`)
- **Categoria**: `CLEANUP` | `RELIABILITY`
- **Status**: `VERIFIED` (Ref: `ADR-062 ┬º6`/`┬º9`, `IMP-0077`, [PR-CORP-080](docs/pull_requests/PR-CORP-080.md), [PR #104](https://github.com/jonatanciamarro/corporate-engineer/pull/104) / merge `c01bd4b`, branch `chore/IMP-0077-onnx-artifact-cleanup`; evid├¬ncia 2026-12-12: `doctor` HEALTHY 5/5, eval v2 **92.68%** (38/41) / v1 **95%** (19/20), limpeza neutra comprovada com a lista antiga de candidatos, golden de caracteriza├º├úo regenerado e hermetizado (`sysinit` ÔåÆ `skills`, falha pr├®-existente desde `4861dd0`), Ruff/Mypy/Secrets/Wiring no gate final; Pre-Flight final 2026-12-12: `audit --strict` PASS (811 passed), smoke 588 PASS, Ruff 0 [347], Mypy 0 [186], secrets 0, wiring PASS; CI: `.gitattributes` fixa `eol=crlf` dos splits selados (hash CRLF preservado, falha pr├®-existente na `main`))
- **Data de Descoberta**: 2026-12-12
- **Problema / Limita├º├úo Atual**: a revis├úo do artefato ([PR-CORP-079](docs/pull_requests/PR-CORP-079.md)) mostrou que `models/model.onnx` (632 MB) ├® um Qwen2 CausalLM inutiliz├ível para o NLI (rejeitado em `41/41` casos), mas ├® o 2┬║ candidato de `_DEFAULT_MODEL_CANDIDATES`; `models/generation_config.json` ├® res├¡duo Qwen2 enganoso e `system_one_nli_onnx_v2.zip` duplica o Int8 com `config.json` divergente.
- **Solu├º├úo Proposta**: remover `models/model.onnx` da lista de candidatos; apagar localmente `model.onnx`, `generation_config.json` e o zip; revalidar `doctor` e `eval-holdout`.
- **Benef├¡cios Esperados**: ~750 MB liberados, zero caminho de fallback garantido e nenhum artefato enganoso no diret├│rio de modelos.
- **Componentes Afetados**: `src/corporate_engineer/system_one/nli_runtime.py`, `models/`.
- **Complexidade**: Baixa (S).
- **Riscos**: perda do zip/backup (mitigado: o Int8 vivo ├® id├¬ntico ao do zip; `model.onnx` pode ser reobtido da origem Qwen externa, se necess├írio).
- **Crit├®rios de Aceite**: `doctor` HEALTHY e `eval-holdout` id├¬ntico com a lista antiga de candidatos (limpeza neutra; o drift hist├│rico vs `ADR-062 ┬º8` est├í registrado em `┬º9` e n├úo ├® atribu├¡do ├á limpeza); nenhuma refer├¬ncia remanescente ao CausalLM na lista de candidatos.

---

### ­ƒö╣ IMP-0078: Executor LLM do Swarm via Servidor Local do OpenCode (`ADR-064`, supersede `IMP-0053`)
- **Categoria**: `ORCHESTRATION` | `CAPABILITY`
- **Status**: `VERIFIED` (MERGED [PR #106](https://github.com/jonatanciamarro/corporate-engineer/pull/106) / `4f5844c`; Ref: `ADR-064`, branch `feat/IMP-0078-swarm-llm-opencode-gates`; evid├¬ncia 2026-12-13: sondas ao vivo no servidor local v2.5.1 provaram `POST /api/experimental/generate/text` at├® o provedor -- `deepseek-v4.1-flash-free` resolve s├│ com `variant:"low"`, demais free resolvem com 429 de quota compartilhada no momento da sonda; TDD `tests/test_swarm_llm_executor.py` REDÔåÆGREEN, transporte falso injet├ível, zero rede nos testes; Pre-Flight 2026-12-13: smoke serial **606 passed** (1 falha pr├®-existente do golden n├úo-herm├®tico ao artefato ONNX, provada por A/B com/sem artefato), Ruff `0` [351], Mypy `0` [188], secrets `0`, wiring/structure/contracts PASS; sonda CLI `--llm` ao vivo degradou por 429 com fallback rotulado `STATIC_PROXY`)
- **Data de Descoberta**: 2026-12-13 (decis├úo de Gate 1 com o usu├írio; `IMP-0053` Coarena registrado como `SUPERSEDED` por este item -- ver `ADR-064 ┬º2`)
- **Problema / Limita├º├úo Atual**: o `SwarmCoordinator` j├í disparava nos Gates 1/2, MCP e CLI, mas s├│ com analisadores determin├¡sticos (`STATIC_PROXY`); n├úo existia cliente LLM em `src/` (o `IMP-0053` aguardava aprova├º├úo desde 2026-12-03). O usu├írio usa o plano free do OpenCode: modelo free-tier s├│ responde dentro do OpenCode (Inference API direta com chave retorna 403), logo "ligar uma LLM" exigia o transporte pelo servidor local do harness, n├úo uma chave no Python.
- **Solu├º├úo Proposta**: `orchestrator/swarm_llm.py` -- settings resolvidas por env (auto dentro da sess├úo do harness via `OPENCODE_SESSION_ID`, nunca sob pytest; `CORP_SWARM_LLM=1/off` for├ºa/mata; `CORP_SWARM_MODEL` default `opencode/deepseek-v4.1-flash-free#low`), transporte `opencode api post /api/experimental/generate/text` via descoberta do CLI empacotado (`shell=False`, timeout clamp 5..120 s), prompt de egress redigido pelo `CanonicalSecretScanner` e limitado (contrato 1200/target 800/evid├¬ncia 800/tools 800 chars), veredito estruturado com veto determin├¡stico e fallback `STATIC_PROXY` rotulado com `FallbackEvent`; marcadores `LLM:APPROVED|REJECTED` / `FALLBACK_DETERMINISTIC:OK|FAIL` interpretados no `dispatch_task` (retrocompat├¡vel com executores legados).
- **Benef├¡cios Esperados**: Gates 1/2 com pareceres LLM reais dentro do harness (plano free, sem credencial no processo), proveni├¬ncia honesta por tarefa no relat├│rio e no `swarm_outcome` do gate; degrada├º├úo graciosa para determin├¡stico em 429/404/timeout.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/swarm_llm.py` (novo), `swarm.py`, `graph.py` (extra├º├úo de `_run_swarm_review`: 1015ÔåÆ981 LOC no baseline), `mcp/tool_handlers.py`, `mcp/tool_specs.py` (`use_llm`), `cli/commands/orchestrator.py` (`--llm/--no-llm`), `models/orchestration.py` (`SwarmLLMSettings`, `SwarmLLMVerdict`), `prompt/refiner.py` (dom├¡nio orchestrator).
- **Complexidade**: M├®dia-Alta (M-L).
- **Riscos**: quota free compartilhada com a sess├úo (429 degrada rotulado, nunca trava); `generate/text` ├® API experimental V2 (mudan├ºa de schema cai no fallback); cada gate paga at├® 3 chamadas paralelas limitadas por timeout.
- **Crit├®rios de Aceite**: Gate 1/2 autom├ítico com LLM quando na sess├úo do harness; `REJECTED` derruba o consenso; falha de transporte vira `STATIC_PROXY` com evento; sucesso de conte├║do ao vivo retestado ap├│s a janela de quota (follow-up do `ADR-064 ┬º5`); su├¡te verde com transporte falso (zero rede), Ruff/Mypy/Secrets/Wiring 0.

---

### ­ƒö╣ IMP-0079: Transporte OpenRouter (opt-in) para o Executor LLM do Swarm (`ADR-064` follow-up)
- **Categoria**: `ORCHESTRATION` | `CAPABILITY`
- **Status**: `VERIFIED` (MERGED [PR #107](https://github.com/jonatanciamarro/corporate-engineer/pull/107) / `b8da755`; branch `feat/IMP-0079-swarm-llm-openrouter`, PR separado ap├│s o merge do [PR #106](https://github.com/jonatanciamarro/corporate-engineer/pull/106) `4f5844c`, conforme decis├úo do usu├írio em 2026-12-13; Ref: `ADR-065`, [PR-CORP-082](docs/pull_requests/PR-CORP-082.md); evid├¬ncia 2026-12-13: `tests/test_swarm_llm_openrouter_transport.py` 12 testes REDÔåÆGREEN com opener fake (zero rede), executor pr├®-existente 19/19 no mesmo arquivo, su├¡tes vizinhas verdes; smoke ao vivo pendente de chave no `.env` do usu├írio; Pre-Flight 2026-12-13: smoke serial **621 passed** (1 falha pr├®-existente do golden, provada por A/B no PR #106), Ruff `0` [354], Mypy `0` [189], secrets/wiring/structure/contracts PASS)
- **Data de Descoberta**: 2026-12-13
- **Problema / Limita├º├úo Atual**: o executor LLM do `IMP-0078` s├│ tem o transporte pelo servidor local do OpenCode, cuja quota free ├® compartilhada com a sess├úo do harness (esgotada nas sondas de 2026-12-13). O usu├írio possui chave de API do OpenRouter, cujo cat├ílogo `:free` (20 req/min; 50 req/dia total no free, 1000/dia com ÔëÑ$10 de cr├®ditos j├í comprados) ├® independente dessa quota.
- **Solu├º├úo Proposta**: segundo perfil de transporte em `orchestrator/swarm_llm.py`, sem tocar no protocolo de marcadores/veredito/fallback: (1) `SwarmLLMSettings.provider: str = "opencode"` resolvido de `CORP_SWARM_PROVIDER` (valores `opencode|openrouter`; desconhecido -> `opencode`, fail-safe local); (2) chave **nunca no DTO nem em log**: resolvida pelo transporte de `OPENROUTER_API_KEY` do ambiente com fallback para o `.env` do workspace (parse simples `KEY=VALUE`, git-ignored; ambiente tem preced├¬ncia); (3) `POST https://openrouter.ai/api/v1/chat/completions` via `urllib` stdlib (`shell=False`, sem depend├¬ncia nova), headers `Authorization: Bearer`, `User-Agent: corporate-engineer-swarm/0.1`, `X-OpenRouter-Title: corporate-engineer`; payload `{model, messages:[{role:"user",content:<prompt>}]}` -- o `_extract_text` atual j├í entende `choices[0].message.content`; (4) `model` = slug ap├│s o prefixo do `model_ref` (ex.: `CORP_SWARM_MODEL=openrouter/meta/muse-ember-1.1:free`; default do perfil `openrouter`: o slug `:free` revalidado no cat├ílogo p├║blico `GET /api/v1/models` no momento da implementa├º├úo -- cat├ílogo rotaciona; em 2026-12-13 havia 11 `:free`, incl. `meta/muse-ember-1.1:free` e `nvidia/nemotron-3.5-*:free`); (5) HTTP 401/402/404/429 viram `SwarmLLMTransportError` (s├│ c├│digo/motivo curto, sem corpo com chave) e caem no fallback `STATIC_PROXY` j├í existente; sem chave com o provedor opt-in, cada chamada falha rotulada (nunca troca de provedor em sil├¬ncio).
- **Benef├¡cios Esperados**: segunda quota free independente (OpenRouter) para os pareceres dos gates, sem depender da janela do plano free do OpenCode; egress externo somente com opt-in expl├¡cito registrado em env.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/swarm_llm.py`, `src/corporate_engineer/models/orchestration.py` (`SwarmLLMSettings.provider`), atualiza├º├úo pontual da asser├º├úo de payload em `tests/test_swarm_llm_executor.py` (modelo passa a viajar como `model_ref` string), `tests/test_swarm_llm_openrouter_transport.py` (novo), `.env.example`, novo ADR (`ADR-065`), `state.md`, doc de PR pr├│pria.
- **Complexidade**: Baixa-M├®dia (S-M) (um transporte HTTP stdlib + resolu├º├úo de chave; protocolo intacto).
- **Riscos**: cota free do OpenRouter ├® **global por conta** (50 req/dia Ôëê 8 runs completos de pipeline com Gate 1+2 ├ù 3 pap├®is no free sem cr├®ditos); churn do cat├ílogo `:free` (slugs aposentados -> `ModelNotFound` -> fallback rotulado); egress para provedor externo s├│ deve ocorrer com o opt-in (privacidade: prompt redigido/limitado como no transporte local).
- **Crit├®rios de Aceite**: sem `CORP_SWARM_PROVIDER=openrouter` o comportamento ├® byte-id├¬ntico ao `IMP-0078`; com opt-in + chave (env ou `.env`), pareceres v├¬m do OpenRouter com o mesmo veredito/fallback; aus├¬ncia de chave/429 degrada rotulado com `FallbackEvent`; testes REDÔåÆGREEN com opener/transporte fake (zero rede), chave fict├¡cia montada por concatena├º├úo (nunca literal no fonte); Pre-Flight completo; smoke ao vivo somente com a chave do usu├írio no `.env` dele.

---

### ­ƒö╣ IMP-0080: Provedor Gen├®rico OpenAI-Compatible (Coarena) para o Executor LLM do Swarm
- **Categoria**: `ORCHESTRATION` | `CAPABILITY`
- **Status**: `VERIFIED` (MERGED [PR #109](https://github.com/jonatanciamarro/corporate-engineer/pull/109) / `3f24442`; branch `feat/IMP-0080-generic-provider`, ap├│s o merge do `IMP-0079`/PR #107; Ref: `ADR-066`, [PR-CORP-084](docs/pull_requests/PR-CORP-084.md); evid├¬ncia 2026-12-13: `tests/test_swarm_llm_coarena_transport.py` 13 testes REDÔåÆGREEN com opener fake (zero rede), su├¡tes do executor 47 passed; auditoria completa pr├®via verde (hooks 5/5, MCP 24 tools, plugin `node --check`, sysinit/doctor, fases com contratos PASS) e Fase 0 refeita na ordem refinerÔåÆcontextoÔåÆo-que-voce-fariaÔåÆmentor; Coarena ao vivo retornou HTTP 503 integral (cat├ílogo + chat, 2 tentativas) com fallback rotulado correto -- conte├║do pendente de disponibilidade do provedor, ver `ADR-066 ┬º1`; Pre-Flight 2026-12-13: smoke serial **638 passed** (1 falha pr├®-existente do golden, provada por A/B no PR #106), Ruff `0` [359], Mypy `0` [191], secrets/wiring/structure/contracts PASS)
- **Data de Descoberta**: 2026-12-13
- **Problema / Limita├º├úo Atual**: o `.env` do workspace j├í cont├®m credenciais Coarena v├ílidas desde 2026-12-03 (`COARENA_API_KEY`, `COARENA_OPENAI_BASE_URL=https://coarena.ai/api/v1`, `COARENA_MODEL=deepseek-v4-1-flash-1017`, validadas nos dois protocolos ├á ├®poca), mas **n├úo existe transporte para elas no c├│digo**: o executor LLM do swarm s├│ fala com o servidor local do OpenCode (default) e com o OpenRouter (opt-in do `IMP-0079`). O que falta para a chave Coarena funcionar ├® um perfil de provedor, n├úo a credencial.
- **Solu├º├úo Proposta**: generalizar o transporte HTTP do `IMP-0079` para um perfil OpenAI-compatible configur├ível (sem duplicar a l├│gica): aceitar `CORP_SWARM_PROVIDER=coarena` (e/ou `openai-compatible` com `CORP_SWARM_BASE_URL` expl├¡cita); base URL resolvida de `CORP_SWARM_BASE_URL` > `COARENA_OPENAI_BASE_URL` (env/`.env`, como as demais settings do `IMP-0079`) com default `https://coarena.ai/api/v1` para o perfil coarena; chave `COARENA_API_KEY` resolvida ambiente > `.env` (mesmo helper do `IMP-0079`, fora do DTO/logs); endpoint `POST {base}/chat/completions`, payload `{model, messages:[user]}` com slug = resto do `model_ref` ap├│s o prefixo do provedor (defaults a revalidar na implementa├º├úo: modelo `deepseek-v4-1-flash-1017` do `.env` atual); erros tipados `coarena:http-<code>` caindo no fallback determin├¡stico rotulado j├í existente (`primary=coarena_generate_text`). Refatora├º├úo sugerida: extrair de `default_openrouter_transport` um n├║cleo `_openai_compatible_transport(payload, settings, *, base_url, api_key, opener)` reutilizado pelos dois perfis.
- **Benef├¡cios Esperados**: a credencial Coarena j├í presente no `.env` passa a servir aos gates (terceira quota independente); o mesmo perfil cobre qualquer endpoint OpenAI-compatible futuro sem c├│digo novo por provedor.
- **Componentes Afetados**: `src/corporate_engineer/orchestrator/swarm_llm.py` (generaliza├º├úo do transporte HTTP + resolu├º├úo de provedor/base/chave), `tests/test_swarm_llm_openrouter_transport.py` (ou arquivo irm├úo para o perfil coarena), `.env.example`, novo ADR (`ADR-066`) ou adendo ao `ADR-065`, `state.md`, doc de PR pr├│pria.
- **Complexidade**: Baixa (S-M) (reuso do transporte do `IMP-0079`; protocolo de veredito/fallback intacto).
- **Riscos**: egress externo somente sob opt-in expl├¡cito (mesma regra do `IMP-0079`); limites/cat├ílogo da Coarena podem ter mudado desde a valida├º├úo de 2026-12-03 -- revalidar endpoint/modelo na implementa├º├úo (a chave j├í est├í no `.env` local, o smoke ao vivo n├úo exige nova credencial); slugs de modelo diferem por provedor (sem prefixo `vendor/` neste caso) -- o parse deve tratar o resto do `model_ref` como slug opaco.
- **Crit├®rios de Aceite**: sem opt-in, comportamento byte-id├¬ntico aos `IMP-0078`/`IMP-0079`; com `CORP_SWARM_PROVIDER=coarena` + chave no `.env`, pareceres v├¬m da Coarena com o mesmo veredito/fallback; aus├¬ncia de chave/erro de rede degrada rotulado com `FallbackEvent`; testes REDÔåÆGREEN com opener fake (zero rede), chave fict├¡cia montada por concatena├º├úo (nunca literal no fonte); Pre-Flight completo; smoke ao vivo usando somente a chave j├í presente no `.env` do workspace.

---

### ­ƒö╣ IMP-0081: Exclus├úo de `.env` Locais do Secret Scan de Diret├│rio
- **Categoria**: `SECURITY` | `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #108](https://github.com/jonatanciamarro/corporate-engineer/pull/108) / `f609f2b`; branch `docs/IMP-0080-generic-provider-registry` -- junto do registro do `IMP-0080`, por necessidade imediata: com a chave OpenRouter no `.env` (configura├º├úo do `IMP-0079`), todo pre-flight/hook passou a reprovar o workspace; evid├¬ncia 2026-12-13: `tests/test_secret_scanner_dotenv_exclusion.py` 4 testes REDÔåÆGREEN, script standalone PASS com a chave real presente, smoke ao vivo do swarm `LLM:APPROVED`/`AGENT_EXECUTED` via OpenRouter; Pre-Flight 2026-12-13: smoke serial **625 passed** (1 falha pr├®-existente do golden, provada por A/B no PR #106), Ruff `0` [356], Mypy `0` [190], secrets/wiring/structure/contracts PASS com a chave real presente)
- **Data de Descoberta**: 2026-12-13
- **Problema / Limita├º├úo Atual**: `CanonicalSecretScanner.scan_directory` ignorava diret├│rios ocultos, mas varria **arquivos** dotfile como `.env`: a chave OpenRouter (`sk-or-ÔÇª`) casa o padr├úo `OpenAI API Key` e todo hook/audit local reprovava um workspace corretamente configurado (a `.env` ├® git-ignored e ├® o lugar sancionado das credenciais locais). O mesmo falso positivo derrubava o parecer determin├¡stico do `security-reviewer` no swarm.
- **Solu├º├úo Proposta**: `scan_directory` pula arquivos `.env`/`.env.*` locais, **exceto** os templates commit├íveis (`.env.example`, `.env.sample`, `.env.template`), que continuam escane├íveis -- um segredo real colado neles segue detectado. `scan_file` expl├¡cito n├úo muda (quem aponta para um `.env` espec├¡fico quer escane├í-lo).
- **Benef├¡cios Esperados**: workspace com credenciais locais (Coarena/OpenRouter/etc.) volta a passar nos gates sem enfraquecer a detec├º├úo no c├│digo versionado; o swarm volta a aprovar evid├¬ncia limpa.
- **Componentes Afetados**: `src/corporate_engineer/quality/secret_scanner.py`, `tests/test_secret_scanner_dotenv_exclusion.py` (novo).
- **Complexidade**: Baixa (S).
- **Riscos**: um `.env` versionado por engano (fora do `.gitignore`) deixaria de ser varrido pelo scan de diret├│rio -- mitigado por: templates continuarem escane├íveis, o scan expl├¡cito de arquivo continuar funcionando e o `.gitignore` do repo j├í cobrir `.env`.
- **Crit├®rios de Aceite**: `.env`/`.env.local`/`.env.production` ignorados no scan de diret├│rio; `.env.example` e arquivos comuns com segredo seguem detectados; scan expl├¡cito de `.env` detecta; su├¡te do scanner verde; pre-flight local verde com chave real presente no `.env`.

---

### ­ƒö╣ IMP-0082: Paridade com o Contrato de Hooks do Claude Code (`ADR-067`)
- **Categoria**: `AUTOMATION` | `SECURITY`
- **Status**: `VERIFIED` (MERGED [PR #110](https://github.com/jonatanciamarro/corporate-engineer/pull/110)..[PR #115](https://github.com/jonatanciamarro/corporate-engineer/pull/115) / `79adbe4`..`5b3ed32`; branch `feat/IMP-0082-claude-hooks-parity-onda1`; Ref: `ADR-067`, [PR-CORP-085](docs/pull_requests/PR-CORP-085.md), an├ílise [ANALYSIS-CLAUDE-HOOKS-PARITY](docs/plans/ANALYSIS-CLAUDE-HOOKS-PARITY.md); evid├¬ncia 2026-12-14: `tests/test_claude_hook_parity.py` 9 REDÔåÆGREEN, adapters 31 passed, comando do settings provado via bash real `rc=0`; Fase 0 na ordem com contratos PASS e Gate 1 aprovado; Pre-Flight 2026-12-14: smoke serial **647 passed** [1 falha pr├®-existente do golden, provada por A/B no PR #106], Ruff `0` [363], Mypy `0` [192], wiring/structure/contracts PASS. Onda 2 (branch `feat/IMP-0082-claude-hooks-parity-onda2`, [PR-CORP-086](docs/pull_requests/PR-CORP-086.md)): campos de entrada repassados, `PermissionRequest` e `PostToolUseFailure` mapeados, `PreToolUse` com `ask`/`additionalContext`; `tests/test_claude_hook_parity_wave2.py` 10 REDÔåÆGREEN (41 no conjunto dos adapters). Onda 3 (branch `feat/IMP-0082-claude-hooks-parity-onda3`, [PR-CORP-087](docs/pull_requests/PR-CORP-087.md)): `async` nos hooks p├│s-execu├º├úo e `terminalSequence` no `Notification` (local, sem dispatch); `tests/test_claude_hook_parity_wave3.py` 5 REDÔåÆGREEN (46 no conjunto das tr├¬s ondas + adapters); follow-ups restantes registrados no `ADR-067 ┬º5`)

---

### ­ƒö╣ IMP-0083: Golden de Caracteriza├º├úo do Pipeline Herm├®tico ao Ambiente
- **Categoria**: `QUALITY` | `RELIABILITY`
- **Status**: `VERIFIED` (MERGED [PR #116](https://github.com/jonatanciamarro/corporate-engineer/pull/116) / `fdba300`; branch `fix/IMP-0083-hermetic-pipeline-golden`; Ref: [PR-CORP-091](docs/pull_requests/PR-CORP-091.md); contexto `ADR-062 ┬º9` / [PR-CORP-080 ┬º5.5](docs/pull_requests/PR-CORP-080.md); evid├¬ncia 2026-12-14: A/B `4 passed` com e sem `models/model_int8.onnx`)
- **Data de Descoberta**: 2026-12-14
- **Problema / Limita├º├úo Atual**: `test_golden_dry_run_pipeline_snapshot` alternava entre `test_sysinit_happy_path` (ONNX presente) e `test_skills_happy_path` (heur├¡stica) conforme o artefato gitignored existisse no workspace -- falhava localmente e passava no CI. Ocasionalmente j├í registrado no PR-CORP-080 ┬º5.5 como "prov├ível res├¡duo de m├íquina", mas a causa real ├® a detec├º├úo sem├óntica de dom├¡nio do `ProactiveAnticipator` (ONNX vs heur├¡stica).
- **Solu├º├úo Proposta**: `_force_heuristic_router(monkeypatch)` no teste fixa `anticipator.SystemOneRouter` no `HeuristicDecisionEngine` determin├¡stico; golden commitado inalterado (heur├¡stica ├® o valor persistido).
- **Benef├¡cios Esperados**: primeira execu├º├úo de smoke 100% verde no workspace; o golden deixa de depender de artefato local e vale igual em CI/local.
- **Componentes Afetados**: `tests/test_graph_decomposition.py` (apenas o teste).
- **Complexidade**: Baixa (S).
- **Riscos**: m├¡nimo (monkeypatch restrito ao teste; nenhum c├│digo de produ├º├úo alterado).
- **Crit├®rios de Aceite**: passa com e sem o artefato; nenhum outro teste afetado; pre-flight verde.

---

### ­ƒö╣ IMP-0084: Contrato `state-branch` Aceita Drift P├│s-Merge
- **Categoria**: `GOVERNANCE` | `RELIABILITY`
- **Status**: `VERIFIED` (MERGED [PR #117](https://github.com/jonatanciamarro/corporate-engineer/pull/117) / `b467ddf`; branch `fix/IMP-0084-state-branch-merged-drift`; Ref: [PR-CORP-092](docs/pull_requests/PR-CORP-092.md); evid├¬ncia 2026-12-14: 2 testes REDÔåÆGREEN em `tests/test_contract_enforcer_auto_pipeline.py`, arquivo 18/18)
- **Data de Descoberta**: 2026-12-14
- **Problema / Limita├º├úo Atual**: ap├│s cada merge, a `main` carrega um `state.md` que lista a branch rec├®m-mergeada; o contrato `state-branch` comparava estritamente com o HEAD e passava a acusar drift em todo hook/audit subsequente, mesmo sem diverg├¬ncia real de trabalho.
- **Solu├º├úo Proposta**: checagem inline em `_check_state_sync` -- s├│ reprova quando a branch registrada difere do HEAD **e n├úo ├® ancestral** dele (`git merge-base --is-ancestor`); branch desconhecida ou n├úo mergeada continua `BLOCK`.
- **Benef├¡cios Esperados**: fim do falso bloqueio p├│s-merge sem afrouxar a disciplina para diverg├¬ncia real.
- **Componentes Afetados**: `src/corporate_engineer/quality/contract_enforcer.py`, `tests/test_contract_enforcer_auto_pipeline.py`.
- **Complexidade**: Baixa (S).
- **Riscos**: m├¡nimo (repo sem git ou branch inexistente caem no comportamento anterior de bloquear).
- **Crit├®rios de Aceite**: drift mergeado n├úo bloqueia; drift n├úo mergeado bloqueia; su├¡te de contratos verde; pre-flight completo.

---

### ­ƒö╣ IMP-0085: Teste CHAOS do Launcher Herm├®tico ao `PATH`
- **Categoria**: `QUALITY` | `RELIABILITY`
- **Status**: `VERIFIED` (MERGED [PR #122](https://github.com/jonatanciamarro/corporate-engineer/pull/122) / `c04f6df`; branch `fix/IMP-0085-path-hermetic-launcher-chaos`; Ref: [PR-CORP-093](docs/pull_requests/PR-CORP-093.md); evid├¬ncia 2026-12-22: RED j├í observado no pre-push de 2026-12-21 (`spawnSync python ENOENT`); GREEN A/B no mesmo teste -- `1 passed` com e sem `.venv\Scripts` no PATH ambiente, arquivo 8/8, smoke **675 passed**, Ruff 0, Mypy 0)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: `tests/test_fallback_telemetry_and_onnx_default.py::test_mcp_wrapper_launch_mcp_mjs_and_hooks_json_prioritize_venv` copia o `launch_mcp.mjs` para um diret├│rio tempor├írio sem `.venv`, cai no fallback `python` do `PATH` e falha com `spawnSync python ENOENT` onde `python` n├úo est├í no `PATH` (caso deste sandbox Windows). O pre-push strict audit reprova por fator de ambiente, n├úo por regress├úo de c├│digo -- evid├¬ncia 2026-12-21/22: o push s├│ passou com `.venv\Scripts` injetado no `PATH`; o teste isolado passa (`1 passed`) com o `PATH` corrigido.
- **Solu├º├úo Proposta**: tornar o subprocesso herm├®tico -- injetar um `PATH` controlado (venv do projeto ou stub de `python` no diret├│rio tempor├írio) via `env=` no `subprocess.run`, como o `IMP-0083` fez com o golden do pipeline; opcionalmente skip estruturado quando o interpretador de fallback n├úo existir.
- **Benef├¡cios Esperados**: pre-push determin├¡stico em qualquer m├íquina, fim da flake dependente de `PATH`, sem afrouxar a cobertura do launcher.
- **Componentes Afetados**: `tests/test_fallback_telemetry_and_onnx_default.py`.
- **Complexidade**: Baixa (S).
- **Riscos**: m├¡nimo (o CHAOS continua exercitando o fallback; apenas o ambiente do subprocesso fica controlado).
- **Crit├®rios de Aceite**: teste passa com e sem `python` no `PATH` (A/B como no `IMP-0083`); pre-push strict audit verde sem workaround de `PATH`; su├¡te smoke verde.

---

### ­ƒö╣ IMP-0086: Audit com Motivo da Falha de Testes
- **Categoria**: `QUALITY` | `DEVELOPER_EXPERIENCE`
- **Status**: `VERIFIED` (MERGED [PR #126](https://github.com/jonatanciamarro/corporate-engineer/pull/126); branch `feat/IMP-0086-sprint2-harness-reliability`; Ref: [PR-CORP-095](docs/pull_requests/PR-CORP-095.md); evid├¬ncia 2026-12-22: `_test_failure_excerpt` imprime os nodeids `FAILED`/`ERROR` (ou ├║ltimo trecho) no modo texto; teste em `tests/test_sprint2_harness_reliability.py`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: `audit --strict` imprime s├│ `ÔØî Strict Test Verification FAIL.` (`cli/commands/quality.py:331`), descartando o `stdout`/`stderr` que `QualityGateRunner.run_tests` j├í retorna (`quality/gate.py:148-154`). Em 2026-12-21, diagnosticar o pre-push reprovado exigiu reexecutar a su├¡te manualmente.
- **Solu├º├úo Proposta**: no modo texto, imprimir o resumo do pytest (`short test summary info`, truncado) ou gravar o output completo em log e apontar o caminho; `--format json` mant├®m o payload integral.
- **Benef├¡cios Esperados**: diagn├│stico direto da falha, menos reexecu├º├Áes de 100ÔÇô600 s.
- **Componentes Afetados**: `src/corporate_engineer/cli/commands/quality.py`, `tests/`.
- **Complexidade**: Baixa-M├®dia (S-M).
- **Riscos**: output gigante no terminal ÔåÆ truncar.
- **Crit├®rios de Aceite**: falha de teste no audit imprime os nodeids que falharam (ou caminho do log); teste unit├írio cobre; smoke verde.

---

### ­ƒö╣ IMP-0087: Workers do Pre-Push Configur├íveis por Ambiente
- **Categoria**: `AUTOMATION` | `RELIABILITY`
- **Status**: `VERIFIED` (MERGED [PR #126](https://github.com/jonatanciamarro/corporate-engineer/pull/126); branch `feat/IMP-0086-sprint2-harness-reliability`; Ref: [PR-CORP-095](docs/pull_requests/PR-CORP-095.md); evid├¬ncia 2026-12-22: template do pre-push usa `--workers "${CORP_PREPUSH_WORKERS:-auto}"`; teste em `tests/test_sprint2_harness_reliability.py`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: `quality/git_hooks_installer.py:100` fixa `--workers auto` no hook gerado. No sandbox de 8 GB / 12 CPUs, `-n auto` derrubou o servidor por press├úo de mem├│ria em 2026-12-21/22; o workaround (`--workers 2`) ├® sobrescrito sempre que o instalador regenera o hook.
- **Solu├º├úo Proposta**: gerar `--workers "${CORP_PREPUSH_WORKERS:-auto}"` (ou ler config do workspace) e documentar em `AGENTS.md`.
- **Benef├¡cios Esperados**: funciona em m├íquinas com pouca RAM sem editar hook.
- **Componentes Afetados**: `quality/git_hooks_installer.py`, `tests/`, docs.
- **Complexidade**: Baixa (S).
- **Riscos**: valor inv├ílido ÔåÆ validar/ignorar no audit.
- **Crit├®rios de Aceite**: hook gerado respeita a vari├ível; default `auto` preservado; teste cobre.

---

### ­ƒö╣ IMP-0088: Auditoria de Drift de Registro do Backlog
- **Categoria**: `GOVERNANCE`
- **Status**: `VERIFIED` (MERGED [PR #128](https://github.com/jonatanciamarro/corporate-engineer/pull/128); branch `feat/IMP-0088-sprint4-governance-eval`; Ref: [PR-CORP-097](docs/pull_requests/PR-CORP-097.md); evid├¬ncia 2026-12-22: contrato `registry-truth` sinaliza `backlog-drift` (WARN) para item `IMPLEMENTED` com branch j├í mergeada, usando `git merge-base --is-ancestor`; WARN vis├¡vel no modo texto; 3 testes em `tests/test_sprint4_governance_eval.py`; os 12 itens dos Sprints 1ÔÇô3 promovidos a `VERIFIED`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: em 2026-12-22, 7 itens estavam `IMPLEMENTED` no backlog mesmo com branches mergeadas; descoberto manualmente. O `contract_enforcer.py` j├í l├¬ o backlog (linha 319) mas n├úo valida status contra merges.
- **Solu├º├úo Proposta**: contrato em `audit --contracts` que sinaliza item `IMPLEMENTED` cuja branch registrada j├í ├® ancestral de `main` (sugerindo promo├º├úo a `VERIFIED`), com a mesma checagem inline `git merge-base --is-ancestor` do `IMP-0084`.
- **Benef├¡cios Esperados**: registro sempre fiel ao git.
- **Componentes Afetados**: `quality/contract_enforcer.py`, `tests/test_contract_enforcer_auto_pipeline.py`.
- **Complexidade**: Baixa-M├®dia (S-M).
- **Riscos**: parsing do markdown fr├ígil ÔåÆ tolerar formatos ausentes.
- **Crit├®rios de Aceite**: mergeado sinaliza; n├úo mergeado n├úo; zero falso positivo no repo real; testes REDÔåÆGREEN.

---

### ­ƒö╣ IMP-0089: Ignorar Logs de Sess├úo no Git
- **Categoria**: `MAINTAINABILITY`
- **Status**: `VERIFIED` (MERGED [PR #125](https://github.com/jonatanciamarro/corporate-engineer/pull/125); branch `feat/IMP-0089-sprint1-registry-session-signal`; Ref: [PR-CORP-094](docs/pull_requests/PR-CORP-094.md); evid├¬ncia 2026-12-22: regra `/*.log` no `.gitignore`, os logs de sess├úo saem do `git status`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: 11 `*.log` de sess├Áes acumulados na raiz sem regra no `.gitignore`, poluindo o `git status`.
- **Solu├º├úo Proposta**: regra `/*.log` (raiz) no `.gitignore`.
- **Benef├¡cios Esperados**: workspace limpo.
- **Componentes Afetados**: `.gitignore`.
- **Complexidade**: Baixa (S).
- **Riscos**: nenhum (logs nunca versionados).
- **Crit├®rios de Aceite**: logs somem do `git status`; nenhum arquivo versionado afetado.

---

### ­ƒö╣ IMP-0090: Hermeticidade Sistem├ítica dos Testes de Subprocesso
- **Categoria**: `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #129](https://github.com/jonatanciamarro/corporate-engineer/pull/129); branch `feat/IMP-0090-sprint5-ai-integration-docs`; Ref: [PR-CORP-098](docs/pull_requests/PR-CORP-098.md); evid├¬ncia 2026-12-22: `tests/test_subprocess_hermeticity.py` trava mecanicamente subprocessos de bin├írio nu sem `env=` com allowlist justificada (git); auditoria encontrou 10 chamadas, todas git)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: testes que disparam subprocessos herdando o ambiente podem flakear por `PATH`/recursos da m├íquina (caso real do `IMP-0085`; no mesmo arquivo, os `subprocess.run` das linhas 260/372/400 ainda herdam o ambiente).
- **Solu├º├úo Proposta**: varredura dos `subprocess.run`/`Popen` em `tests/` sem `env=`; injetar ambiente controlado onde o bin├írio externo ├® o objeto; `skipif` expl├¡cito quando a ferramenta externa n├úo existir.
- **Benef├¡cios Esperados**: pre-push determin├¡stico entre m├íquinas.
- **Componentes Afetados**: `tests/`.
- **Complexidade**: M├®dia (M).
- **Riscos**: excesso de isolamento esconder bugs reais ÔåÆ manter o bin├írio real.
- **Crit├®rios de Aceite**: lista auditada documentada; testes passam com `PATH` m├¡nimo; smoke verde.

---

### ­ƒö╣ IMP-0091: CI N├úo Roda o Tier Slow Duas Vezes
- **Categoria**: `EFFICIENCY` | `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #127](https://github.com/jonatanciamarro/corporate-engineer/pull/127); branch `feat/IMP-0091-sprint3-ci-coverage`; Ref: [PR-CORP-096](docs/pull_requests/PR-CORP-096.md); evid├¬ncia 2026-12-22: job r├ípido com `-m "not slow"`, slow-tier mant├®m `-m slow`; teste em `tests/test_sprint3_ci_coverage.py`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: o job r├ípido roda `pytest tests/ -n auto` sem `-m "not slow"` (`.github/workflows/ci.yml:44`) e o job `slow-tier` roda `-m slow` de novo (`ci.yml:68`) ÔÇö ~223 testes duplicados por PR.
- **Solu├º├úo Proposta**: adicionar `-m "not slow"` ao job r├ípido.
- **Benef├¡cios Esperados**: CI mais r├ípido/barato, sem perda de cobertura.
- **Componentes Afetados**: `.github/workflows/ci.yml`.
- **Complexidade**: Baixa (S).
- **Riscos**: nenhum (o slow continua coberto no job espelho).
- **Crit├®rios de Aceite**: os dois jobs somam a su├¡te completa sem sobreposi├º├úo.

---

### ­ƒö╣ IMP-0092: Gate de Cobertura M├¡nima
- **Categoria**: `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #127](https://github.com/jonatanciamarro/corporate-engineer/pull/127); branch `feat/IMP-0091-sprint3-ci-coverage`; Ref: [PR-CORP-096](docs/pull_requests/PR-CORP-096.md); evid├¬ncia 2026-12-22: baseline medido **87%** na su├¡te completa (904 passed) ÔåÆ `[tool.coverage.report] fail_under = 85`; gate no CI combina os tiers)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: `pytest-cov` instalado, mas sem `--cov-fail-under` nem config de coverage; o baseline medido foi 87% (2026-12-08) e pode cair sem aviso.
- **Solu├º├úo Proposta**: configurar `[tool.coverage]` + `--cov-fail-under` (ex.: 85) no CI e, opcionalmente, no `audit --strict`.
- **Benef├¡cios Esperados**: regress├úo de cobertura vira falha expl├¡cita.
- **Componentes Afetados**: `pyproject.toml`, `.github/workflows/ci.yml`.
- **Complexidade**: Baixa (S).
- **Riscos**: piso alto demais travar PRs ÔåÆ come├ºar no baseline com folga.
- **Crit├®rios de Aceite**: CI falha abaixo do piso; piso documentado.

---

### ­ƒö╣ IMP-0093: `state.md` com Dashboard Compacto e M├®tricas Mais-Recentes-Primeiro
- **Categoria**: `MAINTAINABILITY`
- **Status**: `VERIFIED` (MERGED [PR #125](https://github.com/jonatanciamarro/corporate-engineer/pull/125); branch `feat/IMP-0089-sprint1-registry-session-signal`; Ref: [PR-CORP-094](docs/pull_requests/PR-CORP-094.md); evid├¬ncia 2026-12-22: linha de Testes compactada com o resultado mais recente primeiro e hist├│rico movido para a Se├º├úo 5 sem perda de conte├║do)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: a c├®lula de Testes da Se├º├úo 1 tem 1000+ palavras e come├ºa com `538/538 ... (2026-12-10)`; o `session_start.py:109` exibe esse prefixo como snapshot (real em 2026-12-22: smoke 675 passed).
- **Solu├º├úo Proposta**: encurtar a linha para o ├║ltimo resultado + link para a Se├º├úo 5; mover o hist├│rico para a Se├º├úo 5/arquivo.
- **Benef├¡cios Esperados**: snapshot de sess├úo correto; leitura humana do estado.
- **Componentes Afetados**: `state.md`.
- **Complexidade**: Baixa-M├®dia (S-M).
- **Riscos**: perder hist├│rico ÔåÆ mover, n├úo apagar.
- **Crit├®rios de Aceite**: snapshot mostra o resultado mais recente; hist├│rico preservado na Se├º├úo 5.

---

### ­ƒö╣ IMP-0094: Reconcilia├º├úo da Tabela Resumo do Backlog
- **Categoria**: `GOVERNANCE`
- **Status**: `VERIFIED` (MERGED [PR #125](https://github.com/jonatanciamarro/corporate-engineer/pull/125); branch `feat/IMP-0089-sprint1-registry-session-signal`; Ref: [PR-CORP-094](docs/pull_requests/PR-CORP-094.md); evid├¬ncia 2026-12-22: tabela resumo aposentada com nota de fonte ├║nica nas se├º├Áes detalhadas, eliminando o drift tabela ├ù se├º├Áes)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: a tabela resumo para no `IMP-0054` (linha 81) enquanto as se├º├Áes detalhadas v├úo at├® o `IMP-0085` (~linha 1290).
- **Solu├º├úo Proposta**: completar as linhas faltantes ou aposentar a tabela em favor das se├º├Áes (decidir no item).
- **Benef├¡cios Esperados**: registro sem item faltante nem duplica├º├úo de fonte de verdade.
- **Componentes Afetados**: `.agents/orchestration/improvement-backlog.md`.
- **Complexidade**: Baixa (S).
- **Riscos**: duplica├º├úo de fonte de verdade ÔåÆ preferir aposentar a tabela.
- **Crit├®rios de Aceite**: registro sem item faltante.

---

### ­ƒö╣ IMP-0095: Calibra├º├úo do NLI (Platt/Isot├┤nica) e Decis├úo de Threshold
- **Categoria**: `QUALITY` | `AI`
- **Status**: `VERIFIED` (MERGED [PR #128](https://github.com/jonatanciamarro/corporate-engineer/pull/128); branch `feat/IMP-0088-sprint4-governance-eval`; Ref: [PR-CORP-097](docs/pull_requests/PR-CORP-097.md); evid├¬ncia 2026-12-22: `system_one/calibration.py` com Platt + isot├┤nica (PAVA) + ECE/Brier e DTO `CalibrationReport`; CLI `dataset calibration --input`; 2 testes. Decis├úo de threshold sobre a sem├óntica viva continua pendente de aprova├º├úo do resultado)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: accuracy alta com ECE 0.596 no holdout (`IMP-0056`/`ADR-062`); a calibra├º├úo foi adiada por exigir aprova├º├úo.
- **Solu├º├úo Proposta**: ajustar o calibrador no split de valida├º├úo, avaliar no holdout selado e decidir o threshold com o scorecard; mudan├ºa da sem├óntica viva s├│ ap├│s aprova├º├úo do resultado.
- **Benef├¡cios Esperados**: probabilidades confi├íveis para decis├Áes e gates.
- **Componentes Afetados**: `system_one/`, `eval/`, `models/`.
- **Complexidade**: M├®dia (M).
- **Riscos**: overfit no holdout ÔåÆ calibrar s├│ na valida├º├úo.
- **Crit├®rios de Aceite**: ECE reduzido sem perder accuracy; decis├úo registrada em ADR.

---

### ­ƒö╣ IMP-0096: Check Autom├ítico de Drift do Eval vs `ADR-062 ┬º8`
- **Categoria**: `GOVERNANCE`
- **Status**: `VERIFIED` (MERGED [PR #128](https://github.com/jonatanciamarro/corporate-engineer/pull/128); branch `feat/IMP-0088-sprint4-governance-eval`; Ref: [PR-CORP-097](docs/pull_requests/PR-CORP-097.md); evid├¬ncia 2026-12-22: `parse_adr_baseline_accuracy` + `latest_eval_report` + `check_eval_drift` em `eval/holdout.py`, CLI `eval-drift` (toler├óncia 2 pp) e refiner mapeado; 2 testes)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: o drift dos n├║meros do holdout foi registrado ├á m├úo em `ADR-062 ┬º9`.
- **Solu├º├úo Proposta**: comparar a tabela do ADR com o ├║ltimo relat├│rio persistido em `data/evals/` e alertar quando divergir.
- **Benef├¡cios Esperados**: n├║meros documentados sempre conferem com a execu├º├úo real.
- **Componentes Afetados**: `eval/`, `cli/commands/evaluation.py`, testes.
- **Complexidade**: Baixa (S).
- **Riscos**: relat├│rios ausentes ÔåÆ skip estruturado.
- **Crit├®rios de Aceite**: diverg├¬ncia detectada com mensagem; sem relat├│rio n├úo falha.

---

### ­ƒö╣ IMP-0097: Backoff/Cache Consciente de Quota no Swarm LLM (429)
- **Categoria**: `RELIABILITY`
- **Status**: `VERIFIED` (MERGED [PR #129](https://github.com/jonatanciamarro/corporate-engineer/pull/129); branch `feat/IMP-0090-sprint5-ai-integration-docs`; Ref: [PR-CORP-098](docs/pull_requests/PR-CORP-098.md); evid├¬ncia 2026-12-22: `_generate_text_with_quota_backoff` com cache TTL de 60 s (chave modelo+transporte+prompt) e backoff exponencial s├│ em `http-429`; 2 testes com transporte fake e rel├│gio injetado)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: sondas de 2026-12-13 com 429 de quota free compartilhada; sem retry/cache, cada tentativa gasta quota e degrada o fluxo.
- **Solu├º├úo Proposta**: respeitar `Retry-After`, backoff limitado, cache de resposta por (model, prompt) com TTL curto e marcador de degrada├º├úo expl├¡cito.
- **Benef├¡cios Esperados**: uso di├írio previs├¡vel do plano free.
- **Componentes Afetados**: `orchestrator/swarm_llm.py`, testes.
- **Complexidade**: M├®dia (M).
- **Riscos**: cache mascarar resposta velha ÔåÆ TTL curto.
- **Crit├®rios de Aceite**: 429 n├úo derruba a tarefa; fallback rotulado preservado; testes com transporte fake.

---

### ­ƒö╣ IMP-0098: Smoke ao Vivo do Swarm com Skip Sem Chave + Fixture
- **Categoria**: `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #128](https://github.com/jonatanciamarro/corporate-engineer/pull/128); branch `feat/IMP-0088-sprint4-governance-eval`; Ref: [PR-CORP-097](docs/pull_requests/PR-CORP-097.md); evid├¬ncia 2026-12-22: fixture sanitizada `tests/fixtures/openrouter_chat_completion.json` replayada offline + smoke ao vivo marcado `slow` com skip duplo (`CORP_SWARM_LIVE_SMOKE!=1` ou sem chave); 2 testes)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: o smoke ao vivo do OpenRouter ficou pendente de chave no `.env` (`IMP-0079 ┬º5`).
- **Solu├º├úo Proposta**: teste que pula sem chave e, quando houver, grava fixture sanitizada para regress├úo offline.
- **Benef├¡cios Esperados**: fecha o buraco do transporte vivo sem custo em CI.
- **Componentes Afetados**: `tests/`, `data/`.
- **Complexidade**: Baixa-M├®dia (S-M).
- **Riscos**: fixture conter conte├║do sens├¡vel ÔåÆ sanitizar.
- **Crit├®rios de Aceite**: skip limpo sem chave; fixture sanitizada versionada.

---

### ­ƒö╣ IMP-0099: Mutation Testing Agendado (Nightly)
- **Categoria**: `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #127](https://github.com/jonatanciamarro/corporate-engineer/pull/127); branch `feat/IMP-0091-sprint3-ci-coverage`; Ref: [PR-CORP-096](docs/pull_requests/PR-CORP-096.md); evid├¬ncia 2026-12-22: `.github/workflows/mutation-nightly.yml` com `schedule` + `workflow_dispatch`, `--max-mutants 30`, resumo do score e artifact do relat├│rio)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: `--mutation` existe mas nada o executa periodicamente.
- **Solu├º├úo Proposta**: job noturno (ou workflow manual) nos m├│dulos alterados recentemente, com relat├│rio publicado.
- **Benef├¡cios Esperados**: pega testes fracos que o smoke n├úo pega.
- **Componentes Afetados**: `.github/workflows/`, `quality/mutation.py`.
- **Complexidade**: M├®dia (M).
- **Riscos**: custo de CI ÔåÆ limitar a arquivos alterados e `--max-mutants`.
- **Crit├®rios de Aceite**: relat├│rio gerado; mutantes sobreviventes listados.

---

### ­ƒö╣ IMP-0100: Descoberta de Interpretador no `launch_mcp.mjs` em Paridade com o `doctor`
- **Categoria**: `RELIABILITY`
- **Status**: `VERIFIED` (MERGED [PR #126](https://github.com/jonatanciamarro/corporate-engineer/pull/126); branch `feat/IMP-0086-sprint2-harness-reliability`; Ref: [PR-CORP-095](docs/pull_requests/PR-CORP-095.md); evid├¬ncia 2026-12-22: `launch_mcp.mjs` resolve `CORP_PYTHON_BIN` e locais conhecidos (uv/Python local) via glob m├¡nimo; teste CHAOS com `PATH` vazio passa)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: o launcher tenta `.venv` e depois `python` nu; quando a `.venv` some (3├ù nesta semana), o MCP n├úo sobe se n├úo houver `python` no `PATH`.
- **Solu├º├úo Proposta**: reaproveitar a cadeia de descoberta do `doctor` (uv, py launcher, locais conhecidos) no `launch_mcp.mjs`.
- **Benef├¡cios Esperados**: MCP sobe mesmo com ambiente degradado.
- **Componentes Afetados**: `.agents/plugins/corporate-engineer/launch_mcp.mjs`, `tests/`.
- **Complexidade**: Baixa-M├®dia (S-M).
- **Riscos**: ordem de preced├¬ncia ÔåÆ manter `.venv` primeiro.
- **Crit├®rios de Aceite**: sem `.venv` e sem `python` no `PATH` o MCP sobe via descoberta alternativa; fallback JSON preservado.

---

### ­ƒö╣ IMP-0101: Mensagem de Bloqueio do `pre_tool_security_guard` com Remedia├º├úo Exata
- **Categoria**: `AUTOMATION` | `UX`
- **Status**: `VERIFIED` (MERGED [PR #126](https://github.com/jonatanciamarro/corporate-engineer/pull/126); branch `feat/IMP-0086-sprint2-harness-reliability`; Ref: [PR-CORP-095](docs/pull_requests/PR-CORP-095.md); evid├¬ncia 2026-12-22: `_internal_error_reason` anexa `uv python install 3.11.9` + `uv pip install -e ".[dev,onnx]"` ao deny fail-closed; teste em `tests/test_sprint2_harness_reliability.py`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: com a `.venv` quebrada, o guard fail-closed bloqueia `shell`/`write`/`edit` com texto gen├®rico; a recupera├º├úo foi manual 3├ù nesta semana.
- **Solu├º├úo Proposta**: incluir no bloqueio o comando exato de remedia├º├úo (`uv python install 3.11.9` + `uv pip install -e ".[dev,onnx]"`).
- **Benef├¡cios Esperados**: recupera├º├úo em um passo.
- **Componentes Afetados**: hook `pre_tool_security_guard`, testes de hooks.
- **Complexidade**: Baixa (S).
- **Riscos**: mensagem longa ÔåÆ truncar.
- **Crit├®rios de Aceite**: bloqueio traz o comando; teste cobre.

---

### ­ƒö╣ IMP-0102: Restantes do `ADR-067 ┬º5` (Plugin, HTTP, Locais Extras)
- **Categoria**: `INTEGRATION`
- **Status**: `VERIFIED` (branch `feat/IMP-0090-sprint5-ai-integration-docs`; Ref: [PR-CORP-098](docs/pull_requests/PR-CORP-098.md); evid├¬ncia 2026-12-22: decis├úo registrada por item no `ADR-067 ┬º5` -- `http`/plugin/locais extras sem consumidor real, mantidos fora com justificativa; `.claude/settings.local.json` git-ignored)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: follow-ups deliberadamente fora de escopo: empacotamento dos hooks em plugin, handler `http` e locais de config extras.
- **Solu├º├úo Proposta**: avaliar cada um com o custo/benef├¡cio do `ADR-067 ┬º5` e implementar os aprovados.
- **Benef├¡cios Esperados**: paridade completa com o contrato de hooks do Claude Code.
- **Componentes Afetados**: `.claude/settings.json`, `.codex/hooks.json`, `harness_hook.py`, plugin OpenCode.
- **Complexidade**: M├®dia-Alta (M-L).
- **Riscos**: or├ºamento de 1,5 s do harness.
- **Crit├®rios de Aceite**: decis├úo registrada por item; paridade `hooks.json`├ùplugin preservada.

---

### ­ƒö╣ IMP-0103: Classificar Drift de Branch como "Mergeado" no Resumo de Sess├úo
- **Categoria**: `GOVERNANCE`
- **Status**: `VERIFIED` (MERGED [PR #125](https://github.com/jonatanciamarro/corporate-engineer/pull/125); branch `feat/IMP-0089-sprint1-registry-session-signal`; Ref: [PR-CORP-094](docs/pull_requests/PR-CORP-094.md); evid├¬ncia 2026-12-22: `session_start.py` classifica drift j├í mergeado como `merged` via `git merge-base --is-ancestor` (falha de git mant├®m `drift`); 2 testes novos em `tests/test_runtime_honesty_and_wiring.py`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: o resumo exibe `State.md lists: docs/turnover-118 (drift)` para branch j├í mergeada; o `IMP-0084` j├í aceita esse caso no contrato.
- **Solu├º├úo Proposta**: na exibi├º├úo, classificar com `git merge-base --is-ancestor`: "merged" vs "drift".
- **Benef├¡cios Esperados**: fim do alarme falso no in├¡cio de cada sess├úo.
- **Componentes Afetados**: componente que gera o resumo (hook/plugin), testes.
- **Complexidade**: Baixa (S).
- **Riscos**: nenhum.
- **Crit├®rios de Aceite**: branch mergeada aparece como merged; n├úo mergeada continua drift.

---

### ­ƒö╣ IMP-0104: Cobertura Combinada Fast+Slow
- **Categoria**: `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #127](https://github.com/jonatanciamarro/corporate-engineer/pull/127); branch `feat/IMP-0091-sprint3-ci-coverage`; Ref: [PR-CORP-096](docs/pull_requests/PR-CORP-096.md); evid├¬ncia 2026-12-22: jobs publicam `.coverage.fast`/`.coverage.slow` (artifacts) e o job `coverage-gate` roda `coverage combine` + `coverage report` com o piso do `pyproject.toml`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: os tiers rodam em jobs separados no CI; nenhum agrega a cobertura dos dois.
- **Solu├º├úo Proposta**: publicar `coverage.xml` por job e combinar (artifact + `coverage combine`).
- **Benef├¡cios Esperados**: vis├úo real da cobertura no CI.
- **Componentes Afetados**: `.github/workflows/ci.yml`.
- **Complexidade**: M├®dia (M).
- **Riscos**: combina├º├úo fr├ígil ÔåÆ validar no pr├│prio PR.
- **Crit├®rios de Aceite**: relat├│rio combinado dispon├¡vel no CI.

---

### ­ƒö╣ IMP-0105: `RUNBOOK` Operacional a Partir da Se├º├úo 7 da An├ílise E2E
- **Categoria**: `DOCUMENTATION`
- **Status**: `VERIFIED` (MERGED [PR #129](https://github.com/jonatanciamarro/corporate-engineer/pull/129); branch `feat/IMP-0090-sprint5-ai-integration-docs`; Ref: [PR-CORP-098](docs/pull_requests/PR-CORP-098.md); evid├¬ncia 2026-12-22: `docs/RUNBOOK.md` com 7 se├º├Áes acion├íveis ancoradas em casos reais do repo)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: a an├ílise E2E prop├┤s o lado humano & operacional, mas n├úo h├í runbook acion├ível.
- **Solu├º├úo Proposta**: `docs/RUNBOOK.md` com ambiente quebrado, ticket ruim, review pol├¡tico, on-call/incidente e legado.
- **Benef├¡cios Esperados**: opera├º├úo previs├¡vel em situa├º├Áes reais.
- **Componentes Afetados**: `docs/`.
- **Complexidade**: M├®dia (M).
- **Riscos**: virar texto decorativo ÔåÆ cada se├º├úo com passos acion├íveis.
- **Crit├®rios de Aceite**: runbook revisado com casos reais do repo.
- **Data de Descoberta**: 2026-12-14
- **Problema / Limita├º├úo Atual**: os hooks dos harnesses usavam `python` nu (inexistente no PATH deste sandbox), n├úo fechavam em timeout/crash do guard (`PreToolUse` do Claude segue em falha n├úo-bloqueante), n├úo cobriam `NotebookEdit`/tools MCP e tinham timeouts invertidos; `stop_hook_active` era descartado pelo adapter.
- **Solu├º├úo Proposta (Onda 1)**: `${CLAUDE_PROJECT_DIR}` + cadeia da `.venv` nos lan├ºadores, `onFailure: block`, matcher `NotebookEdit|mcp__.*`, ordering 60 > 45 > 30 s, `stop_hook_active` repassado, Stop com `additionalContext` e `NotebookEdit` normalizado.
- **Benef├¡cios Esperados**: o guard passa a rodar de fato e a fechar em falha; sem bypass por tools MCP/notebooks; Stop sem loop de bloqueio.
- **Componentes Afetados**: `.claude/settings.json`, `.codex/hooks.json`, `harness_hook.py`, `tests/test_claude_hook_parity.py`, governan├ºa.
- **Complexidade**: M├®dia (M) na Onda 1; Ondas 2/3 maiores (`ADR-067 ┬º5`).
- **Riscos**: matcher mais amplo custa mais por tool MCP; `onFailure: block` exige hook saud├ível; `stop_hook_active` mal tratado removeria a prote├º├úo do Stop.
- **Crit├®rios de Aceite**: Onda 1 verde em TDD + pre-flight; configura├º├úo declarativa sem `python` nu; hooks vivos `5/5 rc=0`; plugin OpenCode e `hooks.json`├ùplugin paridade preservadas.


---

### ­ƒö╣ IMP-0106: `state.md` -- Compactar a C├®lula "Ambiente Local"
- **Categoria**: `MAINTAINABILITY`
- **Status**: `VERIFIED` (MERGED [PR #132](https://github.com/jonatanciamarro/corporate-engineer/pull/132); branch `feat/IMP-0106-sprint6-docs-registry`; Ref: [PR-CORP-099](docs/pull_requests/PR-CORP-099.md); evid├¬ncia 2026-12-22: c├®lula resumida ao estado atual e hist├│rico (1.993 chars) movido para a Se├º├úo 5 sem perda)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: a c├®lula "Ambiente Local" da Se├º├úo 1 acumula 1000+ palavras de hist├│rico de recupera├º├Áes; o `IMP-0093` resolveu o mesmo problema na linha de Testes.
- **Solu├º├úo Proposta**: resumir a c├®lula ao estado atual + ponteiro, movendo o hist├│rico para a Se├º├úo 5 (sem perda).
- **Benef├¡cios Esperados**: leitura humana e parse do `session_start` est├íveis.
- **Componentes Afetados**: `state.md`.
- **Complexidade**: Baixa (S).
- **Riscos**: perder hist├│rico ÔåÆ mover, n├úo apagar.
- **Crit├®rios de Aceite**: c├®lula curta; hist├│rico preservado na Se├º├úo 5.

---

### ­ƒö╣ IMP-0107: Documentar `CORP_PREPUSH_WORKERS` no `AGENTS.md`
- **Categoria**: `DOCUMENTATION`
- **Status**: `VERIFIED` (MERGED [PR #132](https://github.com/jonatanciamarro/corporate-engineer/pull/132); branch `feat/IMP-0106-sprint6-docs-registry`; Ref: [PR-CORP-099](docs/pull_requests/PR-CORP-099.md); evid├¬ncia 2026-12-22: vari├ível documentada nos Comandos do `AGENTS.md` com exemplo)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: o `IMP-0087` tornou os workers configur├íveis, mas o `AGENTS.md` (guia operacional) n├úo menciona a vari├ível.
- **Solu├º├úo Proposta**: adicionar `CORP_PREPUSH_WORKERS` (default `auto`) ├ás notas de comandos/ambiente do `AGENTS.md`.
- **Benef├¡cios Esperados**: workaround de mem├│ria documentado, sem edi├º├úo manual do hook.
- **Componentes Afetados**: `AGENTS.md`.
- **Complexidade**: Baixa (S).
- **Riscos**: nenhum.
- **Crit├®rios de Aceite**: vari├ível documentada com exemplo (`CORP_PREPUSH_WORKERS=2`).

---

### ­ƒö╣ IMP-0108: Piso de Cobertura com Ratchet (85 ÔåÆ 87)
- **Categoria**: `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #133](https://github.com/jonatanciamarro/corporate-engineer/pull/133); branch `feat/IMP-0108-sprint7-quality-ci`; Ref: [PR-CORP-100](docs/pull_requests/PR-CORP-100.md); evid├¬ncia 2026-12-22: `fail_under = 87` no `pyproject.toml` (baseline medido 87%) e regra de ratchet documentada no `RUNBOOK`; teste em `tests/test_sprint7_quality_ci.py`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: `fail_under = 85` com baseline medido de 87% (2026-12-22) deixa 2 pp de folga que permitem regress├úo silenciosa.
- **Solu├º├úo Proposta**: subir o piso para 87 e documentar a regra de ratchet (s├│ sobe, nunca desce) no `RUNBOOK`.
- **Benef├¡cios Esperados**: regress├Áes de cobertura capturadas imediatamente.
- **Componentes Afetados**: `pyproject.toml`, `docs/RUNBOOK.md`.
- **Complexidade**: Baixa (S).
- **Riscos**: flutua├º├úo de cobertura entre ambientes ÔåÆ o piso ├® medido no job combinado do CI.
- **Crit├®rios de Aceite**: CI do PR verde com o novo piso; regra documentada.

---

### ­ƒö╣ IMP-0109: MCP Tools Read-Only `eval_drift` e `calibration_report`
- **Categoria**: `INTEGRATION`
- **Status**: `VERIFIED` (MERGED [PR #134](https://github.com/jonatanciamarro/corporate-engineer/pull/134); branch `feat/IMP-0109-sprint8-ai-mcp`; Ref: [PR-CORP-101](docs/pull_requests/PR-CORP-101.md); evid├¬ncia 2026-12-22: tools `eval_drift` e `calibration_report` registradas read-only (`mutating=False`) no `TOOL_SPECS` + handlers; cat├ílogo 25 ÔåÆ 27 com golden regenerado)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: `eval-drift` (`IMP-0096`) e a calibra├º├úo (`IMP-0095`) s├│ s├úo alcan├º├íveis pela CLI; o 6┬║ elo (tool MCP) fica na allowlist em vez de vivo.
- **Solu├º├úo Proposta**: adicionar tools read-only `eval_drift` e `calibration_report` ao `CorporateEngineerMCPServer` (cat├ílogo 25 ÔåÆ 27, golden regenerado).
- **Benef├¡cios Esperados**: agentes consultam drift e calibra├º├úo no loop vivo.
- **Componentes Afetados**: `mcp/server.py`, `tests/golden/mcp_tool_catalog.json`, testes.
- **Complexidade**: M├®dia (M).
- **Riscos**: `mcp/server.py` no baseline estrutural ÔåÆ extrair handlers auxiliares se preciso.
- **Crit├®rios de Aceite**: tools listadas no handshake stdio, read-only, golden atualizado, wiring strict PASS.

---

### ­ƒö╣ IMP-0110: Tend├¬ncia do Mutation Score (Nightly Persistida)
- **Categoria**: `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #133](https://github.com/jonatanciamarro/corporate-engineer/pull/133); branch `feat/IMP-0108-sprint7-quality-ci`; Ref: [PR-CORP-100](docs/pull_requests/PR-CORP-100.md); evid├¬ncia 2026-12-22: `mutation-nightly.yml` com cache rolante `mutation-trend.jsonl` (restore/save) e alerta `::warning::` quando o score cai > 5 pp)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: o relat├│rio noturno (`IMP-0099`) ├® ef├¬mero -- sem hist├│rico n├úo se v├¬ degrada├º├úo do score.
- **Solu├º├úo Proposta**: persistir o resumo por execu├º├úo (artifact + linha no job summary) e comparar com o ├║ltimo valor, alertando se cair mais de 5 pp.
- **Benef├¡cios Esperados**: visibilidade da qualidade da su├¡te ao longo do tempo.
- **Componentes Afetados**: `.github/workflows/mutation-nightly.yml`.
- **Complexidade**: M├®dia (M).
- **Riscos**: sem storage persistente entre runs ÔåÆ artifact + cache ou commit manual; decidir no item.
- **Crit├®rios de Aceite**: compara├º├úo publicada no log do workflow.

---

### ­ƒö╣ IMP-0111: `eval-holdout --dump-pairs` para a Calibra├º├úo
- **Categoria**: `AI` | `QUALITY`
- **Status**: `VERIFIED` (MERGED [PR #134](https://github.com/jonatanciamarro/corporate-engineer/pull/134); branch `feat/IMP-0109-sprint8-ai-mcp`; Ref: [PR-CORP-101](docs/pull_requests/PR-CORP-101.md); evid├¬ncia 2026-12-22: `--dump-pairs` coleta `ranking_pairs` por engine via `ranking_sink` e grava `{prefix}.{engine}.jsonl` consum├¡vel por `dataset calibration --input`; teste de roundtrip)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: a calibra├º├úo (`IMP-0095`) l├¬ pares `(prob, label)` de JSONL manual -- nada no pipeline gera esses pares do holdout real.
- **Solu├º├úo Proposta**: flag `--dump-pairs <path>` no `eval-holdout` gravando os pares do engine avaliado (sanitizados) para alimentar `dataset calibration --input`.
- **Benef├¡cios Esperados**: fecha o loop eval ÔåÆ calibra├º├úo com dados reais.
- **Componentes Afetados**: `eval/holdout.py`, `cli/commands/evaluation.py`, testes.
- **Complexidade**: M├®dia (M).
- **Riscos**: crescer `holdout.py` ÔåÆ extrair helper.
- **Crit├®rios de Aceite**: pares gravados e consum├¡veis pelo calibrador; teste REDÔåÆGREEN.

---

### ­ƒö╣ IMP-0112: Linkar `RUNBOOK.md` no `AGENTS.md` e `README`
- **Categoria**: `DOCUMENTATION`
- **Status**: `VERIFIED` (MERGED [PR #132](https://github.com/jonatanciamarro/corporate-engineer/pull/132); branch `feat/IMP-0106-sprint6-docs-registry`; Ref: [PR-CORP-099](docs/pull_requests/PR-CORP-099.md); evid├¬ncia 2026-12-22: links para `docs/RUNBOOK.md` nos Comandos do `AGENTS.md` e na se├º├úo 9 do `README.md`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: o runbook (`IMP-0105`) n├úo ├® descoberto por quem chega ao repo.
- **Solu├º├úo Proposta**: adicionar links para `docs/RUNBOOK.md` no `AGENTS.md` e no `README.md`.
- **Benef├¡cios Esperados**: opera├º├úo acess├¡vel no momento do incidente.
- **Componentes Afetados**: `AGENTS.md`, `README.md`.
- **Complexidade**: Baixa (S).
- **Riscos**: nenhum.
- **Crit├®rios de Aceite**: links presentes e v├ílidos.

---

### ­ƒö╣ IMP-0113: Workers do Pre-Push Conscientes da RAM Total
- **Categoria**: `RELIABILITY`
- **Status**: `VERIFIED` (MERGED [PR #133](https://github.com/jonatanciamarro/corporate-engineer/pull/133); branch `feat/IMP-0108-sprint7-quality-ci`; Ref: [PR-CORP-100](docs/pull_requests/PR-CORP-100.md); evid├¬ncia 2026-12-22: `_total_ram_gb` (ctypes no Windows, sysconf no POSIX) + `_resolve_worker_count` capando `auto` a 4 workers com aviso em stderr quando RAM < 12 GB; teste com RAM simulada)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: `CORP_PREPUSH_WORKERS` ├® manual; m├íquinas com pouca RAM (8 GB) s├│ descobrem o limite quando o processo ├® morto.
- **Solu├º├úo Proposta**: no `audit`, quando `--workers auto` e a RAM total < 12 GB, reduzir o paralelismo (ex.: min(4, cpu)) com aviso em stderr.
- **Benef├¡cios Esperados**: pre-push est├ível por padr├úo em m├íquinas pequenas.
- **Componentes Afetados**: `quality/gate.py`, `cli/commands/quality.py`, testes.
- **Complexidade**: Baixa-M├®dia (S-M).
- **Riscos**: detec├º├úo de RAM varia por SO ÔåÆ best-effort com fallback para `auto`.
- **Crit├®rios de Aceite**: teste com RAM simulada; pre-push continua verde.

---

### ­ƒö╣ IMP-0114: `state.md` -- Compacta├º├úo Real e Ratchet de Tamanho
- **Categoria**: `MAINTAINABILITY`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-102](docs/pull_requests/PR-CORP-102.md); evid├¬ncia 2026-12-22: state.md 154.947 -> 31.845 bytes (archive v2 sem perda) + contrato `state-size` (BLOCK > 45 KB))
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: o `state.md` tem 154.394 bytes e a pr├│pria Se├º├úo 2 promete "(├Ültimas 3 Ondas + Onda Ativa)", mas cont├®m dezenas de ondas conclu├¡das; o arquivo ├® lido no in├¡cio de toda sess├úo e pelos hooks, com custo de contexto recorrente e parse fr├ígil.
- **Solu├º├úo Proposta**: mover as ondas conclu├¡das para `docs/history/state_archive_v2.md` (sem perda), manter Se├º├úo 1 + onda ativa + ├║ltimas 3 e adicionar contrato/teto de tamanho no `ContractEnforcer` (ou teste) que falha acima do limite e orienta o turnover a arquivar.
- **Benef├¡cios Esperados**: contexto inicial previs├¡vel, sem perda de hist├│rico.
- **Componentes Afetados**: `state.md`, `docs/history/`, `quality/contract_enforcer.py`, testes.
- **Complexidade**: M├®dia (M).
- **Riscos**: remover hist├│rico em vez de mov├¬-lo ÔåÆ regra expl├¡cita de mover, nunca apagar.
- **Crit├®rios de Aceite**: `state.md` abaixo do teto acordado; conte├║do antigo preservado no arquivo; teste REDÔåÆGREEN do contrato.

---

### ­ƒö╣ IMP-0115: ├ìndice Auto-Gerado de ADRs
- **Categoria**: `DOCUMENTATION` | `MAINTAINABILITY`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-102](docs/pull_requests/PR-CORP-102.md); evid├¬ncia 2026-12-22: docs/adr/INDEX.md com 67 ADRs + `scripts/generate_adr_index.py --check`)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: existem 67 arquivos `ADR-*.md` em `docs/adr/` e nenhum ├¡ndice/README; descobrir a decis├úo vigente de um tema exige grep manual.
- **Solu├º├úo Proposta**: gerar `docs/adr/INDEX.md` (ID, t├¡tulo, status/tema) a partir dos t├¡tulos e de um frontmatter m├¡nimo (ou conven├º├úo de nome), com teste-guarda que reprova ├¡ndice desatualizado.
- **Benef├¡cios Esperados**: navega├º├úo imediata e trava mec├ónica contra drift.
- **Componentes Afetados**: `docs/adr/INDEX.md`, gerador em `scripts/` ou CLI, teste.
- **Complexidade**: Baixa (S).
- **Riscos**: ├¡ndice vira teatro se n├úo houver guarda ÔåÆ teste de regenera├º├úo.
- **Crit├®rios de Aceite**: ├¡ndice cobre 100% dos ADRs; teste falha se um ADR novo n├úo for regenerado.

---

### ­ƒö╣ IMP-0116: Contrato de Documenta├º├úo das Vari├íveis de Ambiente
- **Categoria**: `DOCUMENTATION` | `QUALITY`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-102](docs/pull_requests/PR-CORP-102.md); evid├¬ncia 2026-12-22: 7 vari├íveis CORP_* documentadas no .env.example + contrato de drift no teste)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: o c├│digo l├¬ 10+ vari├íveis (`CORP_GIT_TIMEOUT`, `CORP_MCP_STDIO_TIMEOUT`, `CORP_TEST_TIMEOUT`, `CORP_PREPUSH_WORKERS`, `CORP_DISABLE_ONNX_CACHE`, `CORP_STRUCTURAL_BUDGET`, `CORP_S1_CONFIDENCE_FLOOR`, `CORP_SWARM_*`, `CORP_OPENCODE_BIN`...), mas o `.env.example` documenta apenas as do swarm LLM.
- **Solu├º├úo Proposta**: tabela ├║nica em `.env.example` (ou `docs/ENVIRONMENT.md`) + teste que varre `os.environ.get("CORP_...")`/constantes no `src/` e exige que toda vari├ível esteja documentada (e vice-versa, sem entradas podres).
- **Benef├¡cios Esperados**: opera├º├úo previs├¡vel e fim dos knobs "secretos".
- **Componentes Afetados**: `.env.example`, teste novo.
- **Complexidade**: Baixa-M├®dia (S-M).
- **Riscos**: vari├íveis din├ómicas/prefixadas ÔåÆ allowlist expl├¡cita.
- **Crit├®rios de Aceite**: contrato verde no repo inteiro; entrada nova sem doc reprova.

---

### ­ƒö╣ IMP-0117: Job Windows no CI
- **Categoria**: `RELIABILITY` | `CI/CD`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-103](docs/pull_requests/PR-CORP-103.md); evid├¬ncia 2026-12-22: job `windows-smoke` + `timeout-minutes` em todos os jobs + `concurrency` com cancelamento)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: todos os jobs do CI principal rodam em `ubuntu-latest`, mas o alvo operacional real ├® Windows (registro de DLLs, `taskkill /T /F`, resolu├º├úo de `.venv\Scripts`, ctypes de RAM, launchers PowerShell); regress├Áes de plataforma s├│ aparecem na m├íquina do usu├írio.
- **Solu├º├úo Proposta**: job `windows-smoke` (`windows-latest`, tier `not slow`, `-n auto`) + `timeout-minutes` e `concurrency` com cancelamento nos workflows.
- **Benef├¡cios Esperados**: regress├úo Windows capturada no PR e menos runs obsoletos.
- **Componentes Afetados**: `.github/workflows/ci.yml`.
- **Complexidade**: M├®dia (M).
- **Riscos**: runner Windows mais lento/caro ÔåÆ smoke tier e timeout curto.
- **Crit├®rios de Aceite**: job Windows verde em PR de prova, com dura├º├úo aceit├ível.

---

### ­ƒö╣ IMP-0118: `pip-audit` no CI + Dependabot
- **Categoria**: `SECURITY` | `CI/CD`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-103](docs/pull_requests/PR-CORP-103.md); evid├¬ncia 2026-12-22: `pip-audit --skip-editable` no CI + `.github/dependabot.yml` (pip/Actions) + dev deps)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: n├úo h├í varredura de vulnerabilidades em depend├¬ncias nem `dependabot.yml`; o scanner de segredos cobre credenciais, n├úo CVEs de pacotes, e Actions ficam presas em vers├Áes antigas.
- **Solu├º├úo Proposta**: passo `pip-audit` no CI (com allowlist justificada para falso-positivo) e Dependabot semanal para `pip` e `github-actions`.
- **Benef├¡cios Esperados**: CVEs e Actions desatualizadas vis├¡veis e atualiz├íveis por PR.
- **Componentes Afetados**: `.github/workflows/ci.yml`, `.github/dependabot.yml`, `pyproject.toml` (extra `dev`).
- **Complexidade**: Baixa (S).
- **Riscos**: advisory sem fix dispon├¡vel quebra o CI ÔåÆ allowlist com justificativa e data.
- **Crit├®rios de Aceite**: CI executa `pip-audit`; Dependabot abre PR de teste.

---

### ­ƒö╣ IMP-0119: Detec├º├úo Noturna de Testes Flaky
- **Categoria**: `QUALITY` | `RELIABILITY`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-103](docs/pull_requests/PR-CORP-103.md); evid├¬ncia 2026-12-22: `.github/workflows/flaky-nightly.yml` (smoke 2x com ordem aleat├│ria; candidatos em artifact))
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: j├í houve flake real (teste de hook estourando timeout sob carga paralela); n├úo h├í repeti├º├úo, ordem aleat├│ria nem quarentena, ent├úo flakes reaparecem como falha intermitente no pre-push.
- **Solu├º├úo Proposta**: `pytest-randomly` (seed no log) + job noturno repetindo o tier smoke 2├ù e publicando como artifact a lista de testes intermitentes; nada bloqueia o CI principal.
- **Benef├¡cios Esperados**: evid├¬ncia para consertar/quarentenar em vez de rerodar ├ás cegas.
- **Componentes Afetados**: `pyproject.toml`, workflow noturno, `tests/conftest.py`.
- **Complexidade**: M├®dia (M).
- **Riscos**: ordem aleat├│ria exp├Áe depend├¬ncias ocultas entre testes ÔåÆ ganho, n├úo ├®cart dividers.
- **Crit├®rios de Aceite**: relat├│rio noturno publicado com seed e testes inst├íveis.

---

### ­ƒö╣ IMP-0120: Guarda de Rede na Su├¡te (Hermeticidade Mec├ónica)
- **Categoria**: `RELIABILITY` | `QUALITY`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-104](docs/pull_requests/PR-CORP-104.md); evid├¬ncia 2026-12-22: guarda de socket no conftest + marker `allow_network` (smoke ao vivo marcado))
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: o `IMP-0090` tornou os subprocessos herm├®ticos ao bin├írio nu, mas nada impede um teste de abrir socket real: n├úo h├í fixture de rede no `conftest.py`.
- **Solu├º├úo Proposta**: fixture autouse de sess├úo bloqueando `socket.connect`/`create_connection` fora de `localhost`/pipes, com marker `allow_network` para smoke ao vivo (j├í skip sem chave).
- **Benef├¡cios Esperados**: fim do egress acidental e de testes dependentes de rede.
- **Componentes Afetados**: `tests/conftest.py`, marcador no `pyproject.toml`, allowlist pontual.
- **Complexidade**: M├®dia (M).
- **Riscos**: falso bloqueio de clientes leg├¡timos (MCP local) ÔåÆ allowlist de loopback.
- **Crit├®rios de Aceite**: su├¡te verde com a guarda; teste de prova (conex├úo real) reprova sem o marker.

---

### ­ƒö╣ IMP-0121: Sonda `swarm_llm` no `/sysinit`
- **Categoria**: `INTEGRATION` | `OBSERVABILITY`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-104](docs/pull_requests/PR-CORP-104.md); evid├¬ncia 2026-12-22: `probe_swarm_llm_readiness` (provider/modelo/timeout/chave booleana) como 7┬¬ sonda do /sysinit)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: o `/sysinit` cobre estado/git, doctor, ONNX, handshake MCP, fast gate e adapters, mas n├úo o executor LLM dos Gates: provedor, modelo, presen├ºa de chave (sem valor) e timeout s├│ aparecem quando o Gate roda e degrada.
- **Solu├º├úo Proposta**: 7┬¬ sonda read-only reportando `provider`, `model_ref`, chave configurada (booleano), timeout e se est├í na sess├úo do harness; `WARN` quando incompleto, nunca `FAIL` (LLM ├® opcional).
- **Benef├¡cios Esperados**: prontid├úo do swarm vis├¡vel no wake-up.
- **Componentes Afetados**: `orchestrator/sysinit.py`, DTOs em `models/`, testes, `.agents/workflows/sysinit.md`.
- **Complexidade**: Baixa-M├®dia (S-M).
- **Riscos**: sonda fazer chamada de rede no wake-up ÔåÆ apenas leitura de configura├º├úo.
- **Crit├®rios de Aceite**: sonda no relat├│rio (texto/JSON) e no MCP `sysinit_probe`; teste REDÔåÆGREEN.

---

### ­ƒö╣ IMP-0122: Holdout v3 Selado e N├úo Contaminado
- **Categoria**: `AI` | `QUALITY`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-104](docs/pull_requests/PR-CORP-104.md); evid├¬ncia 2026-12-22: `test_v3.jsonl` + `split_v3_manifest.json` (35 respond├¡veis, disjunto de v1/v2) + janela `--since/--no-merges` + ADR-062 ┬º10)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: o `ADR-062` registra que o split v2 pode ter sido informado pela `val` na sele├º├úo (`ADR-048`); os n├║meros de 90ÔÇô92% do ONNX dependem de um conjunto possivelmente contaminado.
- **Solu├º├úo Proposta**: selecionar casos de commits posteriores ao selo v2 (nunca usados em treino/inspe├º├úo), selar com manifesto SHA-256, avaliar ONNX/maioria/heur├¡stica com CI bootstrap e McNemar, e publicar o relat├│rio.
- **Benef├¡cios Esperados**: n├║mero honesto e independente do Sistema 1.
- **Componentes Afetados**: `data/repo_splits/`, `eval/holdout.py`, CLI `eval-holdout --split`, `ADR-062 ┬º9`.
- **Complexidade**: M├®dia (M).
- **Riscos**: `n` pequeno ÔåÆ reportar CI e n├úo concluir al├®m do suportado.
- **Crit├®rios de Aceite**: split v3 selado, relat├│rio reproduz├¡vel, decis├úo documentada de manter/ajustar o selo de 70%.

---

### ­ƒö╣ IMP-0123: Denylist `CLI_ONLY` Expl├¡cita no Reachability
- **Categoria**: `GOVERNANCE` | `ARCHITECTURE`
- **Status**: `VERIFIED` (merged [PR #137](https://github.com/jonatanciamarro/corporate-engineer/pull/137); Ref: [PR-CORP-104](docs/pull_requests/PR-CORP-104.md); evid├¬ncia 2026-12-22: `DEFAULT_CLI_ONLY_ALLOWLIST` (vazia) + detec├º├úo de entradas podres no reachability)
- **Data de Descoberta**: 2026-12-22
- **Problema / Limita├º├úo Atual**: pend├¬ncia registrada no `IMP-0054`: m├│dulos novos que legitimamente s├│ fazem sentido na CLI n├úo t├¬m allowlist expl├¡cita como existe para `OFFLINE_TOOL`, gerando press├úo para "inventar" um elo vivo ou deixar prateleira.
- **Solu├º├úo Proposta**: `DEFAULT_CLI_ONLY_ALLOWLIST` versionada e justificada (com detec├º├úo de entrada podre), mantendo `--strict` reprovando qualquer CLI-only n├úo declarado.
- **Benef├¡cios Esperados**: fecha a ├║ltima brecha de governan├ºa do reachability sem enfraquecer a trava.
- **Componentes Afetados**: `quality/wiring_auditor.py`, `tests/test_runtime_reachability_audit.py`.
- **Complexidade**: Baixa (S).
- **Riscos**: allowlist virar v├ílvula de escape ÔåÆ entradas justificadas e auditoria de entradas podres.
- **Crit├®rios de Aceite**: teste REDÔåÆGREEN; repo real continua zero ├│rf├úos.

---

### ­ƒö╣ IMP-0124: BDD/ATDD ÔÇö Crit├®rios `Given/When/Then` Execut├íveis do `grill-me_v2`
- **Categoria**: `QUALITY` | `GOVERNANCE`
- **Status**: `VERIFIED` (merged [PR #140](https://github.com/jonatanciamarro/corporate-engineer/pull/140); Ref: [PR-CORP-106](docs/pull_requests/PR-CORP-106.md); evid├¬ncia 2026-12-26: RED certificado na Fase 2, GREEN 7 passed na Fase 3, su├¡te completa **959 passed, 1 skipped** + ruff/mypy/secrets 0 + contracts PASS na Fase 4, CI 5/5 verde no PR)
- **Data de Descoberta**: 2026-12-26
- **Problema / Limita├º├úo Atual**: a Fase 1.2 (`grill-me_v2`) extrai requisitos em linguagem natural e a Fase 2 exige TDD, mas n├úo h├í ponte execut├ível entre os crit├®rios de aceite e os testes RED: nenhum artefato BDD/Gherkin (`pytest-bdd`) existe no pipeline vivo (apenas men├º├úo na skill `test-collaboration` da LIBRARY). O SDD atual ├® informal ÔÇö ADR + plano + DTOs dispersos, sem rastreabilidade crit├®rioÔåÆtesteÔåÆc├│digo.
- **Solu├º├úo Proposta**: converter os crit├®rios de aceite de cada `IMP` em cen├írios `.feature` (Given/When/Then) gerados/aprovados na Fase 1.2, executados via `pytest-bdd` como o RED da Fase 2; testes de unidade/PBT/mutation existentes continuam como est├úo. Sem m├│dulo novo ├│rf├úo: wiring via skill `corp-pipeline` (Fases 1.2/2), workflow `.agents/workflows/pipeline.md` e, se houver checker, `audit --contracts` ÔÇö m├│dulo de dom├¡nio novo s├│ com os 6 elos da Invariante 9 ou declarado `OFFLINE_TOOL` justificado.
- **Benef├¡cios Esperados**: requisito negociado com o humano vira teste execut├ível na mesma linguagem; fecha a rastreabilidade specÔåÆteste do SDD informal; RED honesto desde o aceite, n├úo s├│ da unidade.
- **Componentes Afetados**: `.agents/skills/grill-me_v2/`, `.agents/skills/corp-pipeline/SKILL.md` (Fases 1.2/2), `.agents/workflows/pipeline.md`, `tests/` (cen├írios), possivelmente `pyproject.toml` (`pytest-bdd`).
- **Complexidade**: Baixa-M├®dia (S-M) ÔÇö cerim├┤nia, n├úo motor novo.
- **Riscos**: Gherkin virar burocracia/teatro ÔåÆ limitar a MEDIUM/HIGH e a crit├®rios de aceite reais do ticket (fast-path LOW intocado); steps fr├ígeis acoplados ├á implementa├º├úo ÔåÆ steps testam comportamento p├║blico, nunca internals.
- **Crit├®rios de Aceite**: 1 `IMP` piloto com `.feature` ÔåÆ RED na Fase 2 ÔåÆ GREEN na Fase 3; `audit --contracts`/pre-flight verdes; nenhum m├│dulo CLI-only/├│rf├úo novo.

---

### ­ƒö╣ IMP-0125: SDD Formal ÔÇö Artefactos `requirements/design/tasks` Version├íveis com Rastreabilidade
- **Categoria**: `ARCHITECTURE` | `GOVERNANCE`
- **Status**: `VERIFIED` (merged [PR #142](https://github.com/jonatanciamarro/corporate-engineer/pull/142), squash `5ed2714`; Ref: [PR-CORP-108](docs/pull_requests/PR-CORP-108.md); evid├¬ncia 2026-12-26: grill-me_v2 5 n├¡veis + plan_v2 + Gate 1 CONFIRM, RED 7 failed/1 passed, GREEN 8 passed + contratos-alvo 30 passed, ruff 0, mypy 0, secrets 0, `audit --wiring --strict` PASS, `audit --contracts` sem `spec-traceability`, CI 5/5 verde)
- **Data de Descoberta**: 2026-12-26
- **Problema / Limita├º├úo Atual**: o pipeline j├í ├® spec-driven na pr├ítica (`grill-me_v2` ÔåÆ ADR ÔåÆ `plan_v2` com DTOs `_FrozenDTO`, STRIDE e rollback), mas a spec n├úo ├® um artefacto ├║nico version├ível e confer├¡vel: plano ├® artefato de chat (`RequestFeedback`), ADR registra decis├Áes e n├úo requisitos/testes. N├úo h├í como auditar mecanicamente "este requisito foi coberto por este teste/c├│digo".
- **Solu├º├úo Proposta**: artefactos por `IMP` (ex.: `docs/specs/IMP-XXXX/{requirements,design,tasks}.md`) gerados a partir do ADR/`plan_v2` no Gate 1, com IDs est├íveis de requisito; checker read-only em `audit --contracts` reportando requisito sem teste ou teste sem requisito (WARN inicialmente, BLOCK s├│ ap├│s calibra├º├úo). Deriva do `IMP-0124` (cen├írios BDD s├úo a camada execut├ível dos requisitos).
- **Benef├¡cios Esperados**: spec audit├ível e diff├ível no PR; Gate 1/Gate 2 passam a conferir cobertura de requisitos, n├úo s├│ su├¡te verde; base para futuro codegen MDD sem adot├í-lo agora.
- **Componentes Afetados**: `.agents/skills/plan_v2/`, `.agents/skills/corp-pipeline/SKILL.md` (Fase 1.3/Gate 1), `quality/` (checker de contratos), `docs/specs/`, testes do checker.
- **Complexidade**: M├®dia (M) ÔÇö artefactos + checker com paridade anti-teatro.
- **Riscos**: spec virar segunda fonte de verdade divergente do ADR ÔåÆ ADR ├® a decis├úo, spec ├® o requisito test├ível, com link bidirecional obrigat├│rio; custo em tarefas LOW ÔåÆ fast-path dispensado, como nas Fases 1.5ÔÇô1.7.
- **Crit├®rios de Aceite**: piloto MEDIUM/HIGH com spec versionada e checker reportando ├│rf├úos nos dois sentidos; ADR continua fonte das decis├Áes; pre-flight e wiring verdes.

---

### ­ƒö╣ IMP-0126: Contract-Driven Externo ÔÇö Contratos Consumer/Provider das Tools MCP e Hooks
- **Categoria**: `QUALITY` | `INTEGRATION` | `RELIABILITY`
- **Status**: `VERIFIED` (merged [PR #144](https://github.com/jonatanciamarro/corporate-engineer/pull/144), squash `8c7a198`; Ref: [PR-CORP-110](docs/pull_requests/PR-CORP-110.md), turnover [PR-CORP-111](docs/pull_requests/PR-CORP-111.md); evid├¬ncia 2026-12-27: grill-me_v2 5 n├¡veis + plan_v2 + Gates 1/2 CONFIRM em 2026-12-26, RED fail-closed manifesto ausente 3 failed, GREEN 3 passed (re-verificado localmente p├│s-merge), ruff/mypy/secrets 0, `audit --wiring --strict` PASS, CI 5/5 verde; ADR-070)
- **Data de Descoberta**: 2026-12-26
- **Problema / Limita├º├úo Atual**: os contratos hoje s├úo DTOs Pydantic internos (`_FrozenDTO`) e o `audit --wiring` (64/64) prova fia├º├úo, mas nada testa o contrato visto pelo consumidor externo: schemas publicados das 27 tools MCP (`CorporateEngineerMCPServer`), payloads de `.agents/hooks.json`/plugin V2 e paridade harnessÔåöservidor. Um campo renomeado num DTO quebra o harness silenciosamente at├® o runtime.
- **Solu├º├úo Proposta**: testes de contrato consumer/provider no estilo Pact (ou equivalente stdlib/Pydantic sem depend├¬ncia nova, a decidir no Gate 1): gerar/verificar o schema publicado de cada tool MCP e dos eventos de hook contra fixtures versionadas do consumidor; diverg├¬ncia = RED na Fase 4. Reusa `RuntimeReachabilityAudit`/registries como fonte dos consumidores declarados.
- **Benef├¡cios Esperados**: quebra de contrato MCP/hook detectada no pre-flight, n├úo em sess├úo viva; prote├º├úo direta do invariante "100% wired + 100% reachable".
- **Componentes Afetados**: `src/corporate_engineer/mcp/server.py` (registry de tools), `quality/wiring_auditor.py`, `.opencode/plugins/corp-pipeline/`, `.agents/hooks.json`, testes de contrato em `tests/`.
- **Complexidade**: M├®dia (M).
- **Riscos**: fixtures virarem snapshot-teatro que s├│ espelham o c├│digo ÔåÆ gerar fixtures de consumidores declarados nos registries, n├úo do schema em si; escopo explodir ÔåÆ come├ºar pelas 27 tools + 5 hooks vivos.
- **Crit├®rios de Aceite**: muta├º├úo deliberada de campo de DTO/tool ├® capturada por teste de contrato (REDÔåÆGREEN); pre-flight verde; zero ├│rf├úos novos.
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
- **Status**: `IMPLEMENTED` (2026-12-31; PR-CORP-125 / feat/IMP-0134-prepush-fast-blast-radius)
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
- **Status**: `IMPLEMENTED` (Gate 1 CONFIRM 2026-12-30; branch feat/IMP-0140-bdd-tdd-phase; BDD read-only na Fase 2, aviso quando ausente) (aprovado pelo usuario em 2026-12-29 apenas para registro; implementacao exige Gate 1)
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
- **Status**: `IMPLEMENTED` (Gate 1 CONFIRM 2026-12-30; branch feat/IMP-0141-dedupe-dialectical; fonte unica via AnticipationPlan.dialectical_result) (aprovado pelo usuario em 2026-12-29 apenas para registro; implementacao exige Gate 1)
- **Prioridade**: P1 (diagnostico arquitetural do pipeline Fase 0 -> Gate 2, 2026-12-29)
- **Data de Descoberta**: 2026-12-29
- **Problema / Limitacao Atual**: em MEDIUM/HIGH o loop adversarial roda duas vezes no mesmo run: `ProactiveAnticipator.anticipate_with_spec` (chamado por `run_planning_dialectic_phase`) executa `_run_dialectical_stress_test` -> `run_dialectical_loop` na Fase 0 (`orchestrator/anticipator.py`) e, em seguida, `run_planning_dialectic_phase` executa `AdversarialLoopCoordinator.run_dialectical_loop` de novo (`orchestrator/graph_phases.py`) sobre o mesmo plano/risco. Os vereditos podem divergir (um alimenta o resumo do hook/antecipacao e outro alimenta 1.5-1.7/Gate 1), custando tempo/probes/LLM duplicados.
- **Solucao Proposta**: fonte unica de verdade para o veredito adversarial por run: (a) reutilizar o `DialecticalLoopResult` da Fase 0 nas Fases 1.5-1.7 (via `PlanningPhaseOutcome`/contexto do plano) ou (b) no caminho do pipeline, fazer a Fase 0 apenas montar refiner/contexto/risco e delegar o loop adversarial unico para a Fase 1.5, mantendo o hook `proactive_advisor` funcional (resumo leve/derivado). Garantir que `step_red_team`/`step_transcend`/`step_reverify` e checkpoints continuem recebendo o mesmo resultado.
- **Beneficios Esperados**: metade do custo/latencia adversarial em MEDIUM/HIGH; um veredito consistente entre Fase 0, Gates, hooks e `details`; menos chamadas LLM/probes; reduz risco de contradicao.
- **Componentes Afetados**: `orchestrator/anticipator.py`, `orchestrator/graph_phases.py`, `orchestrator/hooks_runner.py`, testes de antecipator/grafo/hooks.
- **Complexidade**: Media (M).
- **Riscos**: quebrar contrato do hook PreInvocation ou de `anticipate_with_spec` (mitigar testes de hooks e compatibilidade de assinatura); perder resumo adversarial no hook se remover da Fase 0 (mitigar manter resumo derivado do resultado unico); ordem de `phase_history`/checkpoints mudar (mitigar preservar transicoes FSM e testar).
- **Criterios de Aceite**: teste com spy/contador prova que run MEDIUM/HIGH executa `run_dialectical_loop` uma unica vez e que o mesmo veredito aparece em `details`, nos steps 1.5-1.7 e no Gate 1; LOW continua sem loop; hook `proactive_advisor` segue retornando resumo valido; pre-flight/wiring verdes.
---

### ✅ IMP-0142: Bootstrap "corp init" para adotar em qualquer repositório
- **Categoria**: `DX` | `ARCH` | `PRODUCT`
- **Status**: `APPROVED` (aprovado pelo usuario em 2027-01-01; ordem P0-1)
- **Prioridade**: P0
- **Data de Descoberta**: 2027-01-01
- **Problema / Limitacao Atual**: ferramenta forte dentro deste repo, mas cara de adotar em projeto externo.
- **Solucao Proposta**: comando `corp init` que detecta stack (Python/Node/TS/Go/Java basico), cria `.corp/config.yml`, instala hooks, gera baseline de auditoria e modo padrao `advisory`; suporta `--dry-run`.
- **Beneficios Esperados**: adocao em horas em repo de empresa; valor imediato sem quebrar fluxo legado.
- **Componentes Afetados**: `cli`, `quality`, `scripts`, `docs`, `hooks`.
- **Complexidade**: Alta (L).
- **Riscos**: falso positivo em repo legado; mitigar com modo advisory, dry-run e nao alterar codigo-fonte do alvo.
- **Criterios de Aceite**: `corp init --dry-run` nao altera nada; `corp init` cria config + instala hooks + gera relatorio inicial; smoke em repo Python e Node; nao altera codigo-fonte do projeto-alvo; RUNBOOK "adotar em 10 minutos".

---

### ✅ IMP-0143: Modos de enforcement por maturidade (advisory -> guarded -> strict)
- **Categoria**: `SECURITY` | `DX` | `CI`
- **Status**: `VERIFIED` (mergeado em 2027-01-01 via PR #180; CI verde)
- **Prioridade**: P0
- **Data de Descoberta**: 2027-01-01
- **Problema / Limitacao Atual**: enforcement total assusta time legado; falta graduacao.
- **Solucao Proposta**: niveis `advisory` (avisa), `guarded` (bloqueia so alto risco), `strict` (bloqueia tudo), configuraveis por repo.
- **Beneficios Esperados**: adocao gradual sem travar entrega.
- **Componentes Afetados**: `quality/gate`, `git_hooks_installer`, `cli`, `config`.
- **Complexidade**: Media (M).
- **Riscos**: time ficar preso no advisory; mitigar com metrica/alerta de divida de enforcement.
- **Criterios de Aceite**: config por repo define modo; bloqueio mostra modo ativo e como mudar conscientemente; default repo novo = advisory (este repo pode manter strict); testes de matriz modo x risco.

---

### ✅ IMP-0144: Relatorio de PR/gate em linguagem clara
- **Categoria**: `DX` | `PRODUCT` | `QA`
- **Status**: `APPROVED` (aprovado pelo usuario em 2027-01-01; ordem P0)
- **Prioridade**: P0
- **Data de Descoberta**: 2027-01-01
- **Problema / Limitacao Atual**: evidencia tecnica existe, mas falta resumo humano pronto para PR.
- **Solucao Proposta**: gerar relatorio padrao: o que mudou, risco, testes rodados, o que nao foi testado, seguranca, rollback, proximos passos.
- **Beneficios Esperados**: confianca para review/gestao; menos ida-e-volta.
- **Componentes Afetados**: `cli`, `orchestrator`, `docs/pull_requests`.
- **Complexidade**: Media (M).
- **Riscos**: greenwashing; mitigar listando apenas evidencia executada.
- **Criterios de Aceite**: comando gera Markdown deterministico a partir de evidencias reais; item nao executado aparece como "NAO EXECUTADO"; inclui risco/impacto/alternativa/rollback; template usado nos PRs.

---

### ✅ IMP-0145: Safe-mode e politica de dados sensiveis (LLM/MCP/logs)
- **Categoria**: `SECURITY` | `PRIVACY`
- **Status**: `APPROVED` (aprovado pelo usuario em 2027-01-01; ordem P0)
- **Prioridade**: P0
- **Data de Descoberta**: 2027-01-01
- **Problema / Limitacao Atual**: falta garantia formal de nao vazar segredo/PII em logs/prompts/ferramentas.
- **Solucao Proposta**: classificacao public/internal/secret, redacao/mascara em logs/prompts, bloqueio de envio de segredos, safe-mode para acoes destrutivas (delete/migracao/infra/prod) com confirmacao humana.
- **Beneficios Esperados**: confianca para uso corporativo real.
- **Componentes Afetados**: `hooks`, `mcp`, `quality/secret_scanner`, `config`.
- **Complexidade**: Media (M).
- **Riscos**: excesso de bloqueio; mitigar com allowlist explicita e remediacao.
- **Criterios de Aceite**: segredo/PII detectado = bloqueio com motivo e correcao; acoes destrutivas exigem confirmacao/gate humano; logs nunca armazenam segredo em claro (teste); politica de dados documentada no RUNBOOK.

---

### ✅ IMP-0146: Professor/Conselheiro com saida padrao em 3 camadas
- **Categoria**: `DX` | `LEARNING` | `PRODUCT`
- **Status**: `APPROVED` (aprovado pelo usuario em 2027-01-01; ordem P0)
- **Prioridade**: P0
- **Data de Descoberta**: 2027-01-01
- **Problema / Limitacao Atual**: mentor util, mas falta formato consistente e didatico.
- **Solucao Proposta**: formato fixo em toda orientacao: **Simples (1 min)** / **Pratico (faca isso)** / **Detalhado (por que/trade-off)** + **Risco/Impacto/Alternativa/Rollback**; "por que e seguro/inseguro" com exemplos do proprio diff.
- **Beneficios Esperados**: acelera junior e da confianca ao senior para delegar.
- **Componentes Afetados**: `orchestrator/staff_mentor`, `cli`, `hooks`.
- **Complexidade**: Media (M).
- **Riscos**: verbosidade; mitigar com modo curto por default e expansao sob demanda.
- **Criterios de Aceite**: template unico em gate/review/erro; inclui risco/impacto/alternativa/rollback quando houver mudanca; modos `--brief` e `--detailed`; testes de snapshot do formato.

---

### ✅ IMP-0147: Modo Live Coding / Interview (raciocinio passo a passo)
- **Categoria**: `LEARNING` | `DX`
- **Status**: `VERIFIED` (mergeado em 2027-01-01 via PR #181; CI verde)
- **Prioridade**: P1
- **Data de Descoberta**: 2027-01-01
- **Problema / Limitacao Atual**: falta treino estruturado de raciocinio para entrevistas/live coding.
- **Solucao Proposta**: modo `coach interview` com roteiro: esclarecer -> exemplos/bordas -> brute force -> otimizar -> invariantes -> testes -> implementar -> complexidade -> "pitch de 90s"; hints graduais; rubrica.
- **Beneficios Esperados**: pratica real de live coding e comunicacao tecnica.
- **Componentes Afetados**: `cli`, `mentor`, `docs`.
- **Complexidade**: Media (M).
- **Riscos**: roteiro rigido; mitigar com niveis iniciante/experiente.
- **Criterios de Aceite**: gera roteiro de live coding com fala sugerida por tarefa/bug; inclui "o que eu diria ao entrevistador" (60-90s); hints graduais (nao entrega solucao de cara); rubrica (correcao, testes, comunicacao, complexidade, seguranca).

---

### ✅ IMP-0148: "Raciocinio por problema" anexado a cada tarefa/PR
- **Categoria**: `LEARNING` | `TRACEABILITY`
- **Status**: `VERIFIED` (mergeado em 2027-01-01 via PR #183; CI verde)
- **Prioridade**: P1
- **Data de Descoberta**: 2027-01-01
- **Problema / Limitacao Atual**: decisoes se perdem; dificil revisar e aprender depois.
- **Solucao Proposta**: artefato `reasoning.md` (ou secao no PR) com problema, hipoteses, opcoes, trade-off, decisao, testes, risco/rollback.
- **Beneficios Esperados**: memoria tecnica + material de estudo.
- **Componentes Afetados**: `orchestrator`, `docs/pull_requests`, `cli`.
- **Complexidade**: Baixa (S).
- **Riscos**: burocracia; mitigar com template curto auto-preenchido.
- **Criterios de Aceite**: template gerado por tarefa; linkado a ticket/ADR/PR/testes; gate valida ausencia (WARN advisory / BLOCK strict) para risco MED/HIGH.

---

### ✅ IMP-0149: Modo Aprendizado (quiz pos-tarefa, glossario, erros comuns)
- **Categoria**: `LEARNING`
- **Status**: `VERIFIED` (mergeado em 2027-01-01 via PR #185; CI verde)
- **Prioridade**: P1
- **Data de Descoberta**: 2027-01-01
- **Problema / Limitacao Atual**: resolver nao garante aprender.
- **Solucao Proposta**: ao final da tarefa gerar 3-5 perguntas baseadas no diff, glossario dos termos usados e erros comuns do tipo de bug.
- **Beneficios Esperados**: retencao; evolucao junior->pleno.
- **Componentes Afetados**: `mentor`, `cli`.
- **Complexidade**: Baixa (S).
- **Riscos**: perguntas genericas; mitigar com base no diff/tarefa real.
- **Criterios de Aceite**: quiz de 3-5 perguntas baseado no diff; gabarito ocultavel (`--reveal`); glossario so com termos que apareceram na tarefa.

---

### ✅ IMP-0150: Explicacao de gate "por que bloqueou / como destravar"
- **Categoria**: `DX` | `GOVERNANCE`
- **Status**: `VERIFIED` (mergeado em 2027-01-01 via PR #187; CI verde)
- **Prioridade**: P1
- **Data de Descoberta**: 2027-01-01
- **Problema / Limitacao Atual**: gate sem explicacao vira frustracao.
- **Solucao Proposta**: toda falha de gate retorna motivo, risco, evidencia, menor passo seguro para destravar e comando exato.
- **Beneficios Esperados**: autonomia do dev; menos bloqueio improdutivo.
- **Componentes Afetados**: `quality/gate`, `cli`, `hooks`.
- **Complexidade**: Baixa (S).
- **Riscos**: mensagem enganosa; mitigar com base na evidencia real do audit.
- **Criterios de Aceite**: 100% dos BLOCKs incluem "como destravar"; inclui comando copiavel; testes para falhas comuns (lint, teste, secret, wiring, contrato).

---

### ✅ IMP-0151: Integracao GitHub/GitLab (checks + comentario de PR)
- **Categoria**: `CI` | `INTEGRATION`
- **Status**: `APPROVED` (aprovado pelo usuario em 2027-01-01; ordem P1)
- **Prioridade**: P1
- **Data de Descoberta**: 2027-01-01
- **Problema / Limitacao Atual**: valor precisa aparecer onde o time trabalha (PR).
- **Solucao Proposta**: publicar resumo do gate/risco/testes como check e comentario de PR (upsert, sem spam).
- **Beneficios Esperados**: visibilidade e adocao pelo time.
- **Componentes Afetados**: `git_provider`, `cli`, templates CI.
- **Complexidade**: Media (M).
- **Riscos**: ruido em PR; mitigar com comentario unico atualizado.
- **Criterios de Aceite**: check de status reflete gate; comentario unico com resumo + evidencias; modo dry-run (nao posta, so gera arquivo).

---

### ✅ IMP-0152: Rastreabilidade SDD/BDD/TDD (req <-> teste <-> codigo <-> PR)
- **Categoria**: `TRACEABILITY` | `QA`
- **Status**: `IMPLEMENTED` (2027-01-02; PR-CORP-136 / branch `feat/IMP-0152-traceability-matrix`; matriz REQ<->teste<->cenario<->codigo<->PR + contrato `req-traceability` + CLI `traceability`; 20 testes verdes)
- **Prioridade**: P1
- **Data de Descoberta**: 2027-01-01
- **Problema / Limitacao Atual**: *DDs existem em partes; falta elo ponta a ponta.
- **Solucao Proposta**: ID de requisito/cenario propagado em spec, teste, commit/PR e relatorio; matriz automatica.
- **Beneficios Esperados**: prova de cobertura de comportamento; auditoria facil.
- **Componentes Afetados**: `spec_scaffold`, `bdd`, `quality`, `docs`.
- **Complexidade**: Media (M).
- **Riscos**: overhead; mitigar obrigando so em risco MEDIUM/HIGH.
- **Criterios de Aceite**: matriz gerada automaticamente (REQ <-> teste <-> arquivo); falha quando requisito MED/HIGH nao tem teste/cenario; exemplo completo no repositorio.

---

### ✅ IMP-0153: Suporte multi-stack e monorepo (perfis de ferramenta)
- **Categoria**: `ARCH` | `DX`
- **Status**: `APPROVED` (aprovado pelo usuario em 2027-01-01; ordem P2)
- **Prioridade**: P2
- **Data de Descoberta**: 2027-01-01
- **Problema / Limitacao Atual**: empresa real usa varias linguagens/repos.
- **Solucao Proposta**: perfis de stack (lint/test/build/security) + deteccao por pacote/servico em monorepo; roda gates so no pacote afetado.
- **Beneficios Esperados**: uso amplo na empresa.
- **Componentes Afetados**: `config`, `cli`, `quality`.
- **Complexidade**: Alta (L).
- **Riscos**: complexidade de configuracao; mitigar com autodeteccao + override simples.
- **Criterios de Aceite**: Python + Node/TS suportados ponta a ponta; monorepo roda gates no pacote afetado (blast radius); config minima por projeto.

---

### ✅ IMP-0154: Metricas de impacto (qualidade, seguranca, velocidade)
- **Categoria**: `OBSERVABILITY` | `PRODUCT`
- **Status**: `APPROVED` (aprovado pelo usuario em 2027-01-01; ordem P2)
- **Prioridade**: P2
- **Data de Descoberta**: 2027-01-01
- **Problema / Limitacao Atual**: dificil provar valor gerado.
- **Solucao Proposta**: metricas locais/CI (gates que bloquearam, regressoes evitadas, tempo de ciclo, cobertura, falhas de seguranca) com export JSON/Markdown.
- **Beneficios Esperados**: evidencia objetiva de impacto.
- **Componentes Afetados**: `telemetry`, `cli`, `reports`.
- **Complexidade**: Media (M).
- **Riscos**: metrica vaidosa; mitigar com poucas metricas acionaveis.
- **Criterios de Aceite**: comando `corp metrics` gera resumo por periodo; export JSON/Markdown; sem dados sensiveis.

---

### ✅ IMP-0155: Playbooks de incidente/rollback e "modo producao segura"
- **Categoria**: `RELIABILITY` | `SECURITY`
- **Status**: `APPROVED` (aprovado pelo usuario em 2027-01-01; ordem P2)
- **Prioridade**: P2
- **Data de Descoberta**: 2027-01-01
- **Problema / Limitacao Atual**: em empresa, saber reverter rapido e diferencial; playbooks incompletos.
- **Solucao Proposta**: playbooks padronizados (bug em prod, migracao falhou, secret vazou) com gatilho, passos, dono, evidencia, pos-mortem e checklist.
- **Beneficios Esperados**: resposta madura a incidentes.
- **Componentes Afetados**: `docs/RUNBOOK.md`, `cli`, `orchestrator`.
- **Complexidade**: Baixa (S).
- **Riscos**: playbook desatualizado; mitigar com revisao por incidente real.
- **Criterios de Aceite**: 3 playbooks prontos (revert, hotfix, vazamento de segredo); cada um com gatilho/passos/dono/evidencia/pos-mortem; exercicio simulado (tabletop) documentado.
