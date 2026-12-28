---
name: corp-pipeline
description: >-
  Complete Corporate End-to-End Engineering Pipeline (Phases 0-6) for enterprise environments.
  Enforces Context Init, Capability Discovery/Routing, Scope Alignment via grill-me_v2 & plan_v2,
  Tri-Phase Adversarial Dialectic (Red Team 1.5, Transcendence 1.6, Re-Verification 1.7 / Chaos Matrix),
  Gate 1, Shift-Left TDD, Surgical Implementation with 3-trial auto-debug, Pre-Flight Quality Gates,
  Gate 2 Delivery with Staff Mentor & remote push pre-PR, and Continuous Improvement + state.md turnover.
---

# Complete Corporate Engineering Pipeline (`corp-pipeline`)

> **Taxonomia/ado??o *DD por risco (can?nica):** `docs/standards/dd-taxonomy-matrix.md` (IMP-0127).

This skill automates and governs the complete software delivery lifecycle for corporate and enterprise environments, ensuring context continuity, architectural immunity via Red Team & Transcendence, strict quality gates, Shift-Left TDD, and compliant Pull Requests.

---

## 🎯 When to Activate
- Automatically activated as the default pipeline protocol or via `/corp-pipeline`.
- Activated whenever implementing enterprise features, bug fixes, or refactoring subject to corporate compliance, branch protection, or team code review.

---

## ▶️ Executar o grafo completo (`/pipeline` / Codex `$corp-pipeline`)

Para rodar as fases de forma executável (checkpoints, Gates 1/2, frontier advisor `o-que-voce-faria`, Staff Mentor, Pre-Flight), siga `.agents/workflows/pipeline.md`:

- Windows: `.venv\Scripts\python.exe -m corporate_engineer.cli run --ticket <TICKET> --task "<TASK>" --format markdown`
- POSIX: `.venv/bin/python -m corporate_engineer.cli run --ticket <TICKET> --task "<TASK>" --format markdown`
- `--interactive-gates` aprova os Gates 1/2; `--dry-run` simula; `--strict-audit` falha fechado em `HARDEN_REQUIRED`.

---

## 🧭 The Complete Deterministic Pipeline (Phases 0–6 + 1.5–1.7)

```text
[Input: Ticket/Demand]
       │
       ▼
[FASE 0: Context Initialization] ──────────────► Leitura de state.md, git & workspace
       │
       ▼
[FASE 1: Governança, Discovery, Routing & Escopo]
  ├─ 1.1: Capability Discovery & Routing (.agents/orchestration/ registries)
  ├─ 1.2: /grill-me_v2 (Adaptativo: Entrevista & ADR em docs/adr/)
  └─ 1.3: /plan_v2 (Trade-off Matrix, STRIDE, Rollback & DTOs _FrozenDTO)
       │
       ▼
[FASE 1.5: Adversarial Red Team Attack] ───────► 5 eixos (Concorrência, SPOF, MCP, Timeouts, Dados)
       │
       ▼
[FASE 1.6: Architecture Transcendence] ────────► Invariantes formais, RLock, Sandbox, Circuit Breakers
       │
       ▼
[FASE 1.7: Re-Verification & Chaos Matrix] ────► Veredito (`dialectic`) + ChaosTestCase[] -> 🔴 GATE 1
       │
       ▼ (Aprovado no Gate 1)
[FASE 2: Shift-Left TDD (RED)] ────────────────► Testes unitários, integração & Chaos Matrix falhando
       │
       ▼
[FASE 3: Implementação Cirúrgica (GREEN)] ─────► Código mínimo + máx 3 retentativas de auto-debug
       │
       ▼
[FASE 4: Pre-Flight Gate & Auditoria] ─────────► pytest + ruff + mypy + secret_scanner + audit --wiring
       │
       ▼
[FASE 5: Entrega Corporativa] ─────────────────► 🔴 GATE 2 (Staff Mentor) ──► git push -u origin ──► PR
       │
       ▼
[FASE 6: Melhoria Contínua & State Turnover] ──► Backlog IMP-XXXX (com consentimento) & atualização state.md
```

---

## 🔹 Fase 0: Context Initialization (`state.md` & Ambiente)

A Fase 0 executa **nesta ordem exata** antes de planejar ou entrevistar o usuário:

- **0.a) Prompt Refiner (primeiro de tudo)**: passe o input original do usuário pelo `ContextAwarePromptRefiner` (MCP/CLI `prompt`, ou o `REF:` do `PreInvocation`) para normalizar intenção, domínio e módulos afetados. Nada é planejado antes disso.
- **0.b) Injeção de Contexto**: leia `state.md` na raiz (estado vivo, testes, pendências, branch ativa), rode `sysinit` / `EnvironmentDoctor` (`doctor`) e verifique status do repositório e restrições do ambiente.
- **0.c) `o-que-voce-faria`**: execute a skill `o-que-voce-faria` (via subagente `frontier-staff-advisor` / MCP `frontier_advise`) sobre o **prompt original + prompt refinado + contexto injetado**, produzindo o diagnóstico de especialista Staff+ × PhD antes de qualquer plano ou pergunta ao usuário.

Somente após `0.a → 0.b → 0.c` o fluxo segue para a Fase 1 (Discovery, `/grill-me_v2`, `/plan_v2`).

---

## 🔹 Fase 1: Governança, Discovery, Contratos & Escopo

A Fase 1 combina descoberta de capacidades (`.agents/orchestration/capability-registry.md`) com as skills **`/grill-me_v2`** e **`/plan_v2`** antes de qualquer código ser escrito:

### 1.1. Capability Discovery & Routing
- Consulte os registros em `.agents/orchestration/` e ferramentas AST/impacto (`ast_symbols`, `blast_radius`) para selecionar a menor combinação efetiva de subagentes (`research`, `self`, `swarm`) e skills.

### 1.2. Refinamento de Requisitos & Síntese de ADR (via `/grill-me_v2`)
- **Modo Adaptativo**:
  - **Nova Feature / Mudança Arquitetural / Escopo Ambíguo**: Executa obrigatoriamente a entrevista investigativa do `/grill-me_v2` via `ask_question` (uma pergunta por vez com opção recomendada).
  - Extrai requisitos não-funcionais (SLAs de latência, throughput, tolerância a falhas e telemetria).
  - **Geração Automática de ADR**: Ao concluir o alinhamento, gera e versiona o arquivo formal em `docs/adr/ADR-<NUM>-<slug>.md`.
  - **BDD/ATDD (IMP-0124 / ADR-068)**: para tarefas `MEDIUM`/`HIGH`, traduza os critérios de aceite acordados em cenários Gherkin (`Given/When/Then`) em `tests/features/*.feature`, executados via `pytest-bdd` como o RED da Fase 2. Steps finos apenas sobre comportamento público, nunca internals; tarefas `LOW` seguem no fast-path, sem `.feature`.
  - **Bugfix Pontual / Escopo 100% Fechado**: A entrevista pode ser dispensada, registrando-se um ADR sucinto ou seguindo direto para o planejamento.

### 1.3. Planejamento Técnico & Contratos Formais (via `/plan_v2`)
- Consome o ADR gerado e consolida o artefato de plano contendo:
  - **Matriz de Trade-offs**: Comparativo entre no mínimo duas abordagens técnicas (latência, custo, complexidade, acoplamento).
  - **Modelagem de Ameaças (STRIDE / OWASP)**: Verificação de autenticação, integridade, autorização e segredos.
  - **Estratégia de Rollback & Análise de Blast Radius**: Procedimento explícito de reversão sem downtime.
  - **Contratos DTOs Formais**: Definição prévia e tipada de schemas `_FrozenDTO` Pydantic v2.
  - **SDD (IMP-0125 / ADR-069)**: para `MEDIUM`/`HIGH`, gerar spec versionável em `docs/specs/IMP-XXXX/{requirements,design,tasks}.md` com IDs estáveis `REQ-IMP-XXXX-NN`; link bidirecional ADR↔spec. Requisitos são testáveis e auditáveis por `audit --contracts` (`spec-traceability`).
  - O plano é gerado como um Artefato interativo no chat com `RequestFeedback: true`.

---

## 🔹 Fases 1.5, 1.6 e 1.7: Loop Dialético Adversarial & Gate 1

Para toda tarefa `MEDIUM` ou `HIGH` (e em todas as execuções completas do `AutonomousEngineeringGraph`), o plano passa obrigatoriamente pelo ciclo dialético antes do Gate 1 (tarefas operacionais `LOW` utilizam Fast-Path Bypass):

### 1.5. Adversarial Red Team Attack (`RED_TEAM`)
- Execute a ferramenta MCP `dialectic` (ou `.venv\Scripts\python -m corporate_engineer.cli dialectic`) para atacar o plano nos 5 eixos críticos: `CONCURRENCY`, `FAULT_TOLERANCE`, `PRIVILEGE_MCP`, `NETWORK_TIMEOUTS` e `DATA_INTEGRITY`.

### 1.6. Architecture Transcendence & Hardening (`TRANSCENDENCE`)
- Converta cada vulnerabilidade detectada em invariantes estruturais formais, contratos imutáveis (`frozen=True`), `threading.RLock()`, `CircuitBreaker` por ferramenta e `AtomicFileSandbox`.

### 1.7. Adversarial Re-Verification & Chaos Matrix (`REVERIFY`)
- Re-audite o plano transcendido para emitir o `AdversarialVerdict` (`VERIFIED` ou `HARDEN_REQUIRED`) e sintetize a **Matriz de Chaos Tests (`ChaosTestCase`)** obrigatória para a Fase 2.

### 🔴 GATE 1 (Confirmação Obrigatória + Subagente `frontier-staff-advisor`)
- Execute automaticamente o subagente **`frontier-staff-advisor`** (skill `o-que-voce-faria` + MCP `frontier_advise` / `gate-advise`) para responder ao Gate 1 com parecer nas 6 etapas (Escada de Agência `0..4`, Pareto, critérios de falsificação e recomendação `CONFIRM` / `DENY` / `REPROMPT`).
- Apresente ao usuário o link do ADR gerado, o Plano Técnico emitido, a spec SDD (`docs/specs/IMP-XXXX/`) quando aplicável, os achados/invariantes de Red Team & Transcendência (`Chaos Matrix`), o parecer do **`frontier-staff-advisor`** e o resumo inicial do **`staff-mentor`**.
- **PARE e aguarde o humano apenas confirmar (`proceed` / `sim`), negar (`não`) ou enviar outro prompt antes de avançar para a Fase 2.**

---

## 🔹 Fase 2: Shift-Left TDD (Contratos em Código)

1. **Detecção de Stack**:
   - Execute o detector automatizado:
     ```powershell
     python .agents/skills/corp-pipeline/scripts/stack_detector.py
     ```
   - Obtém `test_cmd`, `lint_cmd` e `typecheck_cmd`.
2. **Escrever Testes Automatizados (Incluindo Chaos Matrix)**:
   - Crie testes unitários, de integração e os cenários negativos da **Matriz de Chaos Tests (Fase 1.7)** baseados estritamente nos contratos validados na Fase 1.
   - **BDD/ATDD (MEDIUM/HIGH)**: inclua os cenários `.feature` (Given/When/Then) dos critérios de aceite da Fase 1.2 em `tests/features/` com steps em `tests/step_defs/` (`pytest-bdd`) — eles são a camada executável do RED; cenário sem binding de step deve falhar fechado (nunca passar calado).
3. **Certificação RED**:
   - Execute o `test_cmd`.
   - **Assegure que os testes falham pelo motivo esperado antes de prosseguir.**

---

## 🔹 Fase 3: Implementação Cirúrgica & Auto-recuperação

1. **Implementação Mínima**:
   - Escreva apenas o código de produção estritamente necessário para satisfazer os testes da Fase 2.
2. **Execução de Testes (GREEN)**:
   - Execute o `test_cmd`.
3. **Auto-recuperação Cirúrgica (Teto: 3 tentativas)**:
   - Se o teste falhar, analise o traceback isolado e aplique correções cirúrgicas:
     - **Tentativa 1**: Correção de lógica interna ou imports.
     - **Tentativa 2**: Ajuste de tipagem ou contrato de mocks.
     - **Tentativa 3**: Ajuste fino final de runtime.
   - **Se persistir após a 3ª tentativa**: Interrompa imediatamente, exiba o diagnóstico exato e solicite orientação do usuário.

---

## 🔹 Fase 4: Pre-Flight Gate & Auditoria Local

Execute a suíte de conformidade corporativa:
1. **Linter**: Execute o `lint_cmd` detectado (ex: `ruff check .` ou `eslint .`).
2. **Typecheck**: Execute o `typecheck_cmd` detectado (ex: `mypy .` ou `tsc --noEmit`).
3. **Secret Scan**: Execute o scanner de credenciais:
   ```powershell
   python .agents/skills/corp-pipeline/scripts/secret_scanner.py .
   ```
4. **Regressão Global**: Execute a suíte completa de testes do projeto para garantir zero regressões.

---

## 🔹 Fase 5: Entrega Corporativa (Gate 2 & Automação de PR)

1. **🔴 GATE 2 (Confirmação Final + Subagente `frontier-staff-advisor` + Staff Mentor Brief)**:
   - Execute automaticamente o subagente **`frontier-staff-advisor`** (skill `o-que-voce-faria` + MCP `frontier_advise`) sobre os resultados reais do Pre-Flight (`pytest`, `ruff`, `mypy`, `secret_scanner`, `audit --wiring`) e do diff para emitir o parecer final (`CONFIRM` / `DENY`) com rollback e blast radius.
   - Apresente o diff resumido, status de todos os testes, proposta de mensagem de commit semântico, o parecer do **`frontier-staff-advisor`** e o **Brief Automático `staff-mentor`** (adaptativo por risco).
   - Aguarde o humano **confirmar (`proceed` / `sim`), negar (`não`) ou enviar outro prompt** (ou responder ao desafio de Banca Simulada).
2. **Execução Automatizada via `pr_automator.py`**:
   - Uma vez aprovado no Gate 2, a automação executa o script oficial:
     ```powershell
     python .agents/skills/corp-pipeline/scripts/pr_automator.py `
       --ticket-id "<TICKET_ID>" `
       --slug "<slug>" `
       --title "<conventional_commit_title>" `
       --body-file "docs/pull_requests/PR-<TICKET_ID>.md"
     ```
   - O script executa de forma determinística:
     1. Cria e alterna para a branch de feature: `feat/<TICKET_ID>-<slug>` (impedindo commits diretos na `main`).
     2. Realiza o commit atômico no padrão Conventional Commits.
     3. Efetua o push automático para o remote (`origin`) **antes** de gerar qualquer link de PR.
     4. Dispara a abertura do Pull Request via GitHub CLI (`gh pr create`) ou gera o link `quick_pull=1` utilizando o corpo completo gravado em `docs/pull_requests/PR-<TICKET_ID>.md`.
     5. Retorna o link web direto do Pull Request gerado.

---

## 🔹 Fase 6: Melhoria Contínua & State Turnover
1. **Propostas Estruturadas (`[CORP-PIPELINE / IMPROVEMENT DETECTED]`)**:
   - Caso surjam oportunidades de evolução fora do escopo, apresente-as sem implementá-las unilateralmente e salve em `.agents/orchestration/improvement-backlog.md` somente se aprovado pelo usuário.
2. **Atualização Obrigatória do `state.md`**:
   - Atualize métricas do Pre-Flight, entregas da onda, próximos passos e tabela de histórico em `state.md` antes de concluir a sessão.
