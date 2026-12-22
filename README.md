# Corporate Engineer

Framework Python (3.10+) para **engenharia de software assistida por agentes**: análise estática baseada em AST, testes cirúrgicos por *blast radius*, *mutation testing* em sandbox, auditoria de segurança e governança de entrega.

> **Em uma frase:** o agente planeja, se ataca (Red Team), reescreve o plano, escreve o teste que falha, implementa, audita e só entrega se todos os portões passarem.

---

## 1. O Que É (Explicação Direta)

O projeto tem duas metades que se alimentam:

1. **Uma biblioteca de engenharia** (`src/corporate_engineer/`) — motores determinísticos que entendem código via AST: indexar, medir impacto, rodar só os testes afetados, mutar código para achar testes fracos, escanear segredos e auditar se cada módulo está realmente ligado ao loop vivo.
2. **Um orquestrador de agentes** (`.agents/` + `orchestrator/`) — o **Corp-Pipeline**, uma máquina de estados que conduz o trabalho em fases com portões humanos (Gate 1 / Gate 2), checkpoints em disco e hooks que disparam a cada mensagem/ferramenta.

**Regra de ouro do repositório:** nenhum módulo pode ficar "na prateleira". Todo componente precisa estar ligado à cadeia real (contrato Pydantic → export → CLI → MCP/hook → auditoria).

---

## 2. Mapa Mental do Projeto

```mermaid
mindmap
  root((Corporate Engineer))
    Code Intelligence
      AST indexer
      Cache SHA-256
      Blast radius BFS
      Herança e call graph
    Qualidade e Segurança
      Mutation testing sandbox
      Testes cirúrgicos
      Secret scanner
      Wiring auditor
      Reality audit
      Storage cleaner
    Eval e Remediação
      Scorecard semântico
      Holdout calibrado
      Auto-fix AST
    MCP e Resiliência
      Stdio client
      SSE client
      Circuit breaker
      Hub multi-servidor
    Orquestração
      FSM com checkpoints
      Antecipador de escopo
      Red Team adversarial
      Transcendência
      Swarm coordinator
      Frontier advisor
      Staff mentor
      Sysinit universal
    System One
      Roteador heurístico
      ONNX NLI
      Skill router
      Active learning
      Benchmark
    LoRA e Prompt
      Gerador JSONL
      Validador
      Exportador Vertex
      Prompt refiner
    Governança
      ADRs
      Backlog de melhorias
      Hooks de ciclo de vida
      Registros de capacidades
```

---

## 3. Arquitetura do Pacote (`src/corporate_engineer/`)

```mermaid
flowchart TB
    CLI["CLI modular<br/>cli/parser.py + commands/"]
    MCP["MCP Server + Hub<br/>mcp/"]
    HOOKS["Lifecycle Hooks<br/>.agents/hooks.json"]
    ORCH["Orquestrador<br/>orchestrator/"]

    subgraph CORE["Motores Determinísticos"]
        RAG["rag/<br/>AST index + blast radius"]
        QUAL["quality/<br/>mutação, gate, wiring, segredos"]
        EVAL["eval/<br/>scorecard + holdout + fixer"]
        S1["system_one/<br/>router, NLI, skill router"]
        LORA["lora/ + prompt/<br/>dataset e refiner"]
        TEL["telemetry/<br/>tracer + fallback"]
    end

    CLI --> ORCH
    CLI --> QUAL
    CLI --> RAG
    CLI --> EVAL
    CLI --> S1
    CLI --> LORA
    HOOKS --> ORCH
    HOOKS --> QUAL
    MCP --> ORCH
    MCP --> RAG
    MCP --> QUAL
    ORCH --> RAG
    ORCH --> QUAL
    ORCH --> EVAL
    ORCH --> S1
    S1 --> TEL
    ORCH --> TEL
```

| Subsistema | Responsabilidade | Módulos Principais |
|---|---|---|
| **Code Intelligence (`rag/`)** | Indexação AST de classes/herança/chamadas, cache persistente por SHA-256 e análise de *blast radius* via BFS | `ast_indexer.py`, `cached_ast_indexer.py`, `impact.py` |
| **Qualidade & Segurança (`quality/`)** | Sandbox de *mutation testing* com isolamento de `PYTHONPATH`, seleção cirúrgica de testes via `git diff`, scanner canônico de segredos, auditoria de *auto-wiring*, auditoria de realidade, limpeza segura de caches e `EnvironmentDoctor` | `mutation.py`, `surgical_runner.py`, `secret_scanner.py`, `wiring_auditor.py`, `reality_auditor.py`, `storage_cleaner.py`, `doctor.py`, `gate.py` |
| **Eval & Auto-Remediação (`eval/`)** | Scorecard semântico em 5 eixos, harness de holdout calibrado e refatorações AST determinísticas (`-> None` em `__init__`, remoção de defaults mutáveis e `pass` redundante) | `scorecard.py`, `holdout.py`, `fixer.py` |
| **MCP & Resiliência (`mcp/`)** | Adaptador local sandboxed (`shell=False`, allowlist e bloqueio de path traversal), cliente HTTP/JSON-RPC remoto com Bearer auth, `CircuitBreaker` e hub multi-servidor | `client.py`, `hub.py`, `circuit_breaker.py`, `server.py` |
| **Orquestração & Telemetria (`orchestrator/`, `telemetry/`)** | Máquina de estados FSM com checkpoints (`PLANNING → RED_TEAM → TRANSCENDENCE → REVERIFY → TDD → IMPLEMENT → AUDIT → DELIVER`), antecipador de escopo, loop adversarial, advisor de gate, mentor, `sysinit` universal e tracing compatível com OpenTelemetry via `ContextVar` | `graph.py`, `anticipator.py`, `swarm.py`, `adversarial.py`, `frontier_advisor.py`, `staff_mentor.py`, `sysinit.py`, `tracer.py` |
| **System One & LoRA (`system_one/`, `lora/`, `prompt/`)** | Roteamento determinístico por heurísticas + NLI ONNX, roteador de skills, active learning, harness de benchmark, refinador contextual de prompts e gerador/validador/exportador JSONL para Vertex AI SFT | `router.py`, `heuristic_engine.py`, `nli_engine.py`, `skill_router.py`, `active_learning.py`, `benchmark.py`, `refiner.py`, `lora/` |
| **Contratos & CLI (`models.py`, `cli/`)** | Modelos Pydantic v2 (`_FrozenDTO`) e CLI modular dividida por domínio | `models.py`, `cli/parser.py`, `cli/commands/` |

---

## 4. O Pipeline Corp-Pipeline (Fluxograma)

Toda tarefa entra no mesmo loop. As fases `1.5` a `1.7` são o **dialeto adversarial**: antes de planejar de verdade, o agente tenta quebrar a própria ideia.

```mermaid
flowchart TD
    START([Tarefa recebida]) --> P0["0. Contexto<br/>a) Prompt Refiner → b) sysinit/doctor/state.md → c) o-que-voce-faria"]
    P0 --> P1["1. PLANNING<br/>escopo + plano"]
    P1 --> P15["1.5 RED_TEAM<br/>ataque por eixo"]
    P15 --> P16["1.6 TRANSCENDENCE<br/>plano revisado"]
    P16 --> P17["1.7 REVERIFY<br/>Chaos Matrix"]
    P17 -->|VERIFIED / BYPASSED| G1{"Gate 1<br/>aprovação humana"}
    P17 -->|HARDEN_REQUIRED| P16
    G1 -->|aprovado| P2["2. TDD<br/>teste que falha primeiro"]
    G1 -->|rejeitado| P1
    P2 --> P3["3. IMPLEMENT<br/>menor mudança para verde"]
    P3 --> P4["4. AUDIT / PRE-FLIGHT<br/>ruff, mypy, secrets, wiring, pytest"]
    P4 -->|falhou| P3
    P4 -->|passou| G2{"Gate 2<br/>entrega"}
    G2 --> P5["5. DELIVER<br/>commit, push, PR"]
    P5 --> P6["6. MELHORIA CONTÍNUA<br/>state.md + backlog"]
    P6 --> END([Fim])
```

**Leitura prática das fases:**

| Fase | O que acontece de fato | Artefato que sobra |
|---|---|---|
| `0` Contexto | **(a)** refina o input do usuário, **(b)** injeta contexto (`sysinit`/`doctor`/`state.md`/git), **(c)** roda `o-que-voce-faria` sobre prompt original + refinado + contexto | diagnóstico Staff+ antes de qualquer plano |
| `1` Planning | escopo alinhado (`grill-me_v2`) e plano (`plan_v2`) | plano + ADR quando há decisão de arquitetura |
| `1.5` Red Team | ataque por eixo: concorrência, falhas, privilégio, rede, integridade | `RedTeamAttackReport` com veredito por eixo |
| `1.6` Transcendence | reescreve o plano corrigindo o que o ataque achou | `TranscendencePlan` |
| `1.7` Re-Verify | Chaos Matrix: cenários de caos e invariantes estruturais | bloqueio se `HARDEN_REQUIRED` |
| Gate 1 | `frontier-staff-advisor` (`o-que-voce-faria`) + **Staff Mentor** + aprovação humana | decisão registrada |
| `2` TDD | teste **falha** antes da implementação | teste novo em `tests/` |
| `3` Implement | menor mudança possível até o verde | código em `src/` |
| `4` Audit | `ruff`, `mypy`, `secret_scanner`, `audit --wiring`, `pytest` | portões 0 erro |
| Gate 2 | `frontier-staff-advisor` + **Staff Mentor** (brief 3 camadas + quiz opcional) + aprovação humana | commit convencional |
| `5` Deliver | push + PR (nunca um link 404) | PR na `origin` |
| `6` Melhoria | atualiza `state.md` e o backlog | continuidade entre sessões |

> A FSM acima é a fonte única de verdade no código (`PIPELINE_PHASES` / `PIPELINE_TRANSITIONS` em `orchestrator/graph.py`) e pode ser exportada com `corporate-engineer dag`.

---

## 5. Como o Agente Dispara os Hooks (Sequência)

```mermaid
sequenceDiagram
    participant U as Usuário
    participant H as Harness (OpenCode / Claude / Codex)
    participant P as Plugin de ciclo de vida
    participant R as run_hook.py
    participant M as MCP Server
    participant E as Motores

    U->>H: mensagem
    H->>P: evento prompt / tool / idle
    P->>R: payload traduzido
    R->>E: pre_invocation, pre/post tool, stop
    E-->>R: contexto injetado / allow-deny
    R-->>P: saída JSON
    P-->>H: injeta contexto ou bloqueia
    H->>M: chamada de ferramenta MCP
    M->>E: executa motor correspondente
    E-->>M: resultado tipado
    M-->>H: resposta JSON-RPC
    H-->>U: resposta final
```

**Explicação direta:** hooks são o "sistema nervoso" (rodam antes/depois de cada ação); o servidor MCP é o "sistema muscular" (expõe os motores como ferramentas chamáveis). O `RuntimeReachabilityAudit` verifica que ambos estão conectados de verdade, sem módulos órfãos.

---

## 6. Instalação & Quickstart

```bash
python -m venv .venv
# Windows (PowerShell): .venv\Scripts\Activate.ps1
# Linux/macOS: source .venv/bin/activate

pip install -e ".[dev,test]"
# opcional para o Sistema 1 neural:
pip install -e ".[onnx]"
```

### Comandos Principais da CLI

```bash
# Saúde do workspace e wake-up universal (sondas reais: git, ambiente, ONNX, MCP, wiring)
corporate-engineer sysinit --format markdown
corporate-engineer doctor --fix

# Auditoria de auto-wiring (exportação, testes e orfandade em src/)
corporate-engineer audit --wiring --strict

# Contrato executável de ordem de fases e pré-condições dos Gates
corporate-engineer audit --phases

# Scorecard semântico AST (complexidade, tipagem, contratos)
corporate-engineer eval src/corporate_engineer/

# Indexação AST e cálculo de blast radius
corporate-engineer index --path src/
corporate-engineer blast-radius --target src/corporate_engineer/mcp/client.py

# Seleção e execução cirúrgica de testes afetados pelo git diff
corporate-engineer test-surgical

# Auto-remediação AST determinística (dry-run ou aplicando alterações)
corporate-engineer fix --auto --path src/

# Simulação completa do pipeline com checkpoints em disco
corporate-engineer run --ticket DEMO-101 --task "Auditar módulo MCP" --dry-run

# FSM do pipeline em Mermaid
corporate-engineer dag
```

<details>
<summary><b>Todos os subcomandos registrados</b> (click para abrir)</summary>

`run`, `index`, `audit`, `dag`, `mcp`, `pr`, `eval`, `blast-radius`, `telemetry`, `test-surgical`, `decide`, `dataset`, `fix`, `clean`, `doctor`, `benchmark`, `swarm`, `prompt`, `lora`, `anticipate`, `dialectic`, `staff-brief`, `gate-advise`, `eval-holdout`, `sysinit`.

</details>

---

## 7. Status de Maturidade dos Módulos

Transparência sobre o estado atual de implementação (detalhes e roadmap em [improvement-backlog.md](./.agents/orchestration/improvement-backlog.md)):

- **Determinísticos / Prontos para Uso**:
  - `rag/` (`ASTCodebaseIndexer`, `CachedASTCodebaseIndexer`, `BlastRadiusAnalyzer`)
  - `quality/` (`ASTMutationEngine`, `SurgicalTestRunner`, `CanonicalSecretScanner`, `SafeStorageCleaner`, `CapabilityWiringAuditor`, `RuntimeReachabilityAudit`, `EnvironmentDoctor`, `QualityGateRunner`)
  - `eval/` (`SemanticCodeEvaluator`, `ASTSelfHealingFixer`, harness de holdout)
  - `mcp/` (`LocalMCPToolAdapter` com `shell=False` e proteção de traversal, `CircuitBreaker`, `MCPEnterpriseHub`, `CorporateEngineerMCPServer`)
  - `telemetry/` (`AgentTracer` com `contextvars.ContextVar`, `FallbackEvent`)
- **Protótipos / Heurísticos (Roadmap P1–P2)**:
  - `system_one/`: `HeuristicDecisionEngine` está funcional e offline; `ONNXNLIDecisionEngine` já roda com pesos reais, mas com fallback heurístico quando o modelo não está disponível (`IMP-0036`).
  - `orchestrator/swarm.py` & `graph.py`: operam em modo determinístico/simulado com templates e análise local até a integração de executores plugáveis (`IMP-0038`).
  - `mcp/client.py` (`RemoteMCPSSEClient`): consome respostas JSON-RPC HTTP e já faz parsing de `text/event-stream` (`IMP-0037`).

---

## 8. Qualidade, Testes & CI

O projeto mantém gate estrito local e no GitHub Actions ([ci.yml](./.github/workflows/ci.yml) e [self-heal.yml](./.github/workflows/self-heal.yml)):

```bash
ruff check .
ruff format --check .
mypy .
python .agents/skills/corp-pipeline/scripts/secret_scanner.py .
pytest -q
```

A suíte é dividida em **tiers**: o marker `slow` isola os testes E2E/pipeline pesados; o `pre-push` roda o tier rápido e o CI mantém um job espelho para o tier lento.

---

## 9. Governança & Documentação

```mermaid
flowchart LR
    ADR["docs/adr/<br/>decisões de arquitetura"] --> CODE["src/"]
    BACKLOG[".agents/orchestration/<br/>improvement-backlog.md"] --> CODE
    STATE["state.md<br/>estado da sessão"] --> CODE
    CODE --> PR["docs/pull_requests/<br/>PR-CORP-*.md"]
    PR --> MAIN["origin/main"]
```

- **Decisões de Arquitetura (ADRs)**: [docs/adr/](./docs/adr/)
- **Backlog Contínuo de Melhorias**: [.agents/orchestration/improvement-backlog.md](./.agents/orchestration/improvement-backlog.md)
- **Pipeline Corporativo & Skills**: [.agents/skills/corp-pipeline/SKILL.md](./.agents/skills/corp-pipeline/SKILL.md)
- **Estado Atual da Sessão**: [state.md](./state.md)
- **Runbook Operacional**: [docs/RUNBOOK.md](./docs/RUNBOOK.md)
- **Regras para Agentes**: [AGENTS.md](./AGENTS.md)
