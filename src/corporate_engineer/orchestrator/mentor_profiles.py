"""Data-driven pedagogical and Staff interview profiles for the mentor engine.

Extracted from ``staff_mentor`` (IMP-0068 / ADR-038) to keep the engine module
within its structural budget.
"""

from __future__ import annotations

from dataclasses import dataclass

from corporate_engineer.models import LaymanAnalogyBlock, ProductionTipBlock


@dataclass(frozen=True)
class KnowledgeProfile:
    """Data-driven pedagogical and Staff interview profile for a technical theme."""

    domain: str
    keywords: tuple[str, ...]
    analogy: LaymanAnalogyBlock
    tips: tuple[ProductionTipBlock, ...]
    chosen_approach: str
    rejected_alternative: str
    invariant_protected: str
    follow_ups: tuple[str, str]
    quiz_prompt: str
    quiz_rubric: tuple[str, ...]


_PROFILES: tuple[KnowledgeProfile, ...] = (
    KnowledgeProfile(
        domain="mcp",
        keywords=(
            "mcp",
            "circuitbreaker",
            "circuit breaker",
            "sse",
            "stdio",
            "json-rpc",
            "timeout",
        ),
        analogy=LaymanAnalogyBlock(
            title="Disjuntor Elétrico & Porteiro de Protocolo",
            everyday_analogy=(
                "Imagine o disjuntor do quadro de energia da sua casa: se um chuveiro entra em curto, "
                "o disjuntor desarma na hora para não queimar a fiação do prédio inteiro. Em APIs/MCP, "
                "quando um servidor externo trava, o Circuit Breaker corta a chamada rápido (fail-fast) "
                "em vez de deixar todas as requisições presas na fila."
            ),
            code_bridge=(
                "No cliente MCP/SSE, estados CLOSED/OPEN/HALF_OPEN combinados com timeouts explícitos e "
                "confinamento de caminho impedem que um endpoint lento ou malicioso congele ou vaze o servidor."
            ),
        ),
        tips=(
            ProductionTipBlock(
                title="Timeouts + Circuit Breaker antes de Retries cegos",
                deep_explanation=(
                    "Retries sem backoff nem Circuit Breaker multiplicam o tráfego em serviços já degradados "
                    "(retry storm), esgotando threads e file descriptors."
                ),
                production_trick=(
                    "Sempre defina timeout explícito de I/O, limite de retentativas com backoff e isole "
                    "cada conector por estado de circuito independente."
                ),
                pitfall_to_avoid=(
                    "Usar subprocess/HTTP sem timeout ou aceitar paths relativos não confinados em tools MCP."
                ),
            ),
            ProductionTipBlock(
                title="Menor Privilégio em Ferramentas MCP (allow_mutations=False)",
                deep_explanation=(
                    "Separar tools read-only de mutações impede que prompts ambíguos alterem arquivos ou "
                    "executem código fora do workspace confinado."
                ),
                production_trick=(
                    "Valide paths com resolve().relative_to(workspace_root) e bloqueie bytes nulos antes de abrir arquivos."
                ),
                pitfall_to_avoid=(
                    "Confiar em checagens de string como `'..' not in path` em vez de resolução canônica do Path."
                ),
            ),
        ),
        chosen_approach="Isolamento com timeout explícito, CircuitBreaker e confinamento estrito de caminho",
        rejected_alternative="Retries síncronos ilimitados sem estado de circuito ou checagem superficial de string",
        invariant_protected="Fail-fast previsível sem cascata de travamentos nem path traversal",
        follow_ups=(
            "Se o endpoint externo voltar intermitente no estado HALF_OPEN, como você evita um thundering herd de múltiplas threads testando ao mesmo tempo?",
            "Qual métrica ou alerta de telemetria prova em produção que o Circuit Breaker está protegendo o SLA sem gerar falsos positivos?",
        ),
        quiz_prompt=(
            "Por que um Circuit Breaker com fail-fast e confinamento de caminho supera um loop simples de retry "
            "ao integrar ferramentas MCP/SSE em produção?"
        ),
        quiz_rubric=("fail-fast", "timeout", "blast radius", "cascata"),
    ),
    KnowledgeProfile(
        domain="orchestrator",
        keywords=(
            "thread",
            "rlock",
            "lock",
            "worker",
            "pool",
            "concorr",
            "race",
            "dag",
            "swarm",
            "rollback",
        ),
        analogy=LaymanAnalogyBlock(
            title="Cozinha com Comandas Individuais vs Balcão Único",
            everyday_analogy=(
                "Se três cozinheiros tentarem escrever ao mesmo tempo na mesma folha de papel rasurando os pedidos, "
                "os pratos saem errados. A solução é cada um trabalhar com uma cópia imutável da comanda e usar "
                "um semáforo (lock reentrante) apenas na hora de registrar o pedido pronto no quadro."
            ),
            code_bridge=(
                "Modelos Pydantic `_FrozenDTO` evitam mutação concorrente silenciosa, enquanto `RLock` protege "
                "somente as seções críticas compartilhadas com isolamento por worker."
            ),
        ),
        tips=(
            ProductionTipBlock(
                title="Imutabilidade (_FrozenDTO) elimina metade dos bugs de concorrência",
                deep_explanation=(
                    "Objetos mutáveis compartilhados entre threads criam race conditions difíceis de reproduzir; "
                    "`model_copy(update=...)` gera uma nova versão sem alterar referências em voo."
                ),
                production_trick=(
                    "Mantenha DTOs de entrada/saída congelados (`frozen=True`) e confine mutações controladas "
                    "a um único coordenador protegido por `threading.RLock`."
                ),
                pitfall_to_avoid=(
                    "Fazer monkeypatch em estado global (como `os.name`) ou mutar listas/dicts recebidos por referência."
                ),
            ),
            ProductionTipBlock(
                title="Degradação Graciosa & Rollback Atômico",
                deep_explanation=(
                    "Em pipelines multi-etapa ou paralelos, uma falha parcial não pode deixar arquivos corrompidos "
                    "nem engolir exceções silenciosamente."
                ),
                production_trick=(
                    "Modele estados explícitos de erro/skip (`SKIPPED`, `SIMULATED_NO_EXECUTOR`) em vez de retornar sucesso falso."
                ),
                pitfall_to_avoid=(
                    "Usar `except Exception: pass` escondendo falhas de timeout, I/O ou dependências ausentes."
                ),
            ),
        ),
        chosen_approach="Contratos imutáveis `_FrozenDTO` + sincronização reentrante (`RLock`) e estados explícitos",
        rejected_alternative="Estado mutável compartilhado in-place ou supressão silenciosa de falhas",
        invariant_protected="Integridade de estado sob concorrência e honestidade determinística de execução",
        follow_ups=(
            "Quando o custo de copiar DTOs imutáveis com `model_copy` passa a ser um gargalo, e como você mediria antes de otimizar?",
            "Como garantir que a ordem de aquisição de múltiplos locks nunca produza deadlock sob carga?",
        ),
        quiz_prompt=(
            "Como DTOs imutáveis (`_FrozenDTO`) e isolamento de estado evitam race conditions em pools concorrentes "
            "e qual o trade-off dessa escolha?"
        ),
        quiz_rubric=("imutab", "race", "trade-off", "lock"),
    ),
    KnowledgeProfile(
        domain="rag",
        keywords=("ast", "blast", "radius", "cache", "sha", "index", "symbol", "grafo"),
        analogy=LaymanAnalogyBlock(
            title="Planta Hidráulica com Etiqueta de Lacração",
            everyday_analogy=(
                "Antes de quebrar uma parede, um engenheiro olha a planta para saber quais apartamentos ficam sem água "
                "(Blast Radius). E se a parede não mudou desde a última inspeção (hash SHA-256 igual), ele não precisa "
                "quebrar o reboco de novo para conferir."
            ),
            code_bridge=(
                "O `BlastRadiusAnalyzer` percorre o grafo reverso de chamadas/imports via AST, e o cache por hash "
                "SHA-256 de conteúdo invalida automaticamente apenas os arquivos que realmente mudaram."
            ),
        ),
        tips=(
            ProductionTipBlock(
                title="AST vence regex/substring em auditoria de código",
                deep_explanation=(
                    "Busca textual por substring gera falsos positivos em comentários e strings; a árvore sintática (AST) "
                    "enxerga imports, aliases e referências reais com precisão estrutural."
                ),
                production_trick=(
                    "Indexe cache pelo SHA-256 do conteúdo em vez do timestamp/caminho para manter determinismo em CI e branches."
                ),
                pitfall_to_avoid=(
                    "Confiar em `mtime` de arquivos em containers/CI onde o checkout redefine todas as datas de modificação."
                ),
            ),
            ProductionTipBlock(
                title="Testes Cirúrgicos orientados pelo Raio de Impacto",
                deep_explanation=(
                    "Cruzar `git diff` com o grafo reverso permite rodar primeiro os testes impactados (feedback em segundos) "
                    "antes da suíte global de regressão."
                ),
                production_trick=(
                    "Sempre tenha fallback determinístico para a suíte completa quando a mudança atingir modelos centrais (`models.py`)."
                ),
                pitfall_to_avoid=(
                    "Pular a regressão global após validar apenas testes unitários locais."
                ),
            ),
        ),
        chosen_approach="Análise estrutural via AST + cache endereçado por conteúdo (SHA-256)",
        rejected_alternative="Busca textual por regex/substring ou cache baseado em timestamp/caminho",
        invariant_protected="Zero falsos positivos por comentários e invalidação automática de cache",
        follow_ups=(
            "Como você trata imports dinâmicos (`importlib`) que não são visíveis estaticamente na AST?",
            "O que acontece com o tamanho do cache em monorepos de 50 mil arquivos e qual política de eviction você adotaria?",
        ),
        quiz_prompt=(
            "Por que invalidar cache de análise estática por hash SHA-256 de conteúdo e usar AST em vez de regex "
            "é superior em pipelines de CI/CD?"
        ),
        quiz_rubric=("sha", "ast", "determin", "falso"),
    ),
    KnowledgeProfile(
        domain="quality",
        keywords=(
            "test",
            "tdd",
            "pytest",
            "wiring",
            "audit",
            "secret",
            "ruff",
            "mypy",
            "quality",
            "mentor",
        ),
        analogy=LaymanAnalogyBlock(
            title="Checklist Pré-Voo + Inspetor de Fiação",
            everyday_analogy=(
                "Um avião não decola só porque o motor ligou: existe um checklist pré-voo que confere combustível, "
                "sensores e se nenhum fio ficou solto no painel. Aqui, `pytest`, `ruff`, `mypy`, `secret_scanner` e "
                "`audit --wiring` garantem que nenhuma peça nova nasceu desconectada."
            ),
            code_bridge=(
                "Shift-Left TDD prova o erro antes da implementação (RED → GREEN), enquanto o `CapabilityWiringAuditor` "
                "verifica via AST que todo módulo em `src/` tem export, teste e conexão real."
            ),
        ),
        tips=(
            ProductionTipBlock(
                title="Injete dependências na borda (Boundary Injection) para testes limpos",
                deep_explanation=(
                    "Mutar variáveis globais de ambiente ou módulos da stdlib (`os.name`) contamina o runtime inteiro do "
                    "processo de teste (como `pathlib` e plugins do `pytest`)."
                ),
                production_trick=(
                    "Passe `os_name: str | None = None` ou objetos `Path`/`Clock` como parâmetros opcionais testáveis."
                ),
                pitfall_to_avoid=(
                    "Usar mocks excessivos que testam a implementação interna em vez do contrato observável."
                ),
            ),
            ProductionTipBlock(
                title="Auto-Wiring evita 'código zumbi' no repositório",
                deep_explanation=(
                    "Módulos criados sem exportação em `__all__`, sem registro em CLI/Refiner e sem teste dedicado viram "
                    "dívida técnica silenciosa."
                ),
                production_trick=(
                    "Rode `audit --strict --wiring` e o scanner de segredos antes de todo commit para zerar regressões."
                ),
                pitfall_to_avoid=(
                    "Aprovar PRs com módulos órfãos ou segredos mascarados apenas em logs."
                ),
            ),
        ),
        chosen_approach="Shift-Left TDD + Portões estáticos (`ruff`, `mypy`, `secret_scan`, `audit --wiring`)",
        rejected_alternative="Testar apenas após concluir todo o código ou ignorar verificação de wiring/tipos",
        invariant_protected="Contratos verificáveis, zero segredos expostos e zero módulos órfãos",
        follow_ups=(
            "Como evitar que uma suíte de testes Shift-Left fique acoplada demais à implementação e quebre a cada refatoração?",
            "Qual a diferença prática entre cobertura de linha (line coverage) e mutation testing para confiar em testes gerados por IA?",
        ),
        quiz_prompt=(
            "Qual é a diferença real entre testar um contrato na borda com injeção explícita versus mutar estado global, "
            "e por que o auto-wiring importa na escala de equipe?"
        ),
        quiz_rubric=("contrato", "inje", "global", "wiring"),
    ),
)

_FALLBACK_PROFILE = _PROFILES[-1]


def select_knowledge_profile(topic: str, domain: str | None) -> KnowledgeProfile:
    """Select the best matching pedagogical profile via topic keywords or explicit domain."""
    topic_lower = topic.lower()
    for profile in _PROFILES:
        if any(keyword in topic_lower for keyword in profile.keywords):
            return profile
    if domain:
        domain_lower = domain.strip().lower()
        for profile in _PROFILES:
            if profile.domain == domain_lower:
                return profile
    return _FALLBACK_PROFILE
