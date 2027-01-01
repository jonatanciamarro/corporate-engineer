"""Deterministic live-coding / interview coaching plan (IMP-0147).

Generates a stepwise reasoning script (clarify -> examples/edges -> brute force
-> optimize -> invariants -> tests -> implement -> complexity -> 90s pitch),
graduated hints, and a rubric. No LLM, no network.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

Level = Literal["junior", "senior"]


class Hint(BaseModel):
    model_config = ConfigDict(frozen=True)

    level: int
    title: str
    text: str


class RubricItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    dimension: str
    what_good_looks_like: str


class InterviewPlan(BaseModel):
    model_config = ConfigDict(frozen=True)

    problem: str
    level: Level
    language: str = "python"
    clarify_questions: tuple[str, ...] = ()
    edge_cases: tuple[str, ...] = ()
    brute_force: str = ""
    optimize: str = ""
    invariants: tuple[str, ...] = ()
    test_plan: tuple[str, ...] = ()
    implementation_steps: tuple[str, ...] = ()
    complexity: str = ""
    pitch_90s: str = ""
    hints: tuple[Hint, ...] = ()
    rubric: tuple[RubricItem, ...] = ()


def build_interview_plan(
    *, problem: str, level: Level = "junior", language: str = "python"
) -> InterviewPlan:
    p = " ".join(problem.split()).strip() or "Problema nao informado"
    is_senior = level == "senior"

    clarify = (
        "Qual e a entrada exata, faixa de tamanho e tipos (vazio, negativo, duplicados)?",
        "Qual e a saida esperada em caso de empate/nao encontrado? Existe erro ou valor sentinela?",
        "Ha restricoes de tempo/memoria, latencia ou ambiente (streaming, concorrencia)?",
        "Posso assumir dados validos ou preciso validar/defender entradas hostis?",
    )
    edges = (
        "Entrada vazia/minima (0 ou 1 elemento).",
        "Valores limite (max int, strings vazias, Unicode) e duplicados.",
        "Caso sem solucao / conflito.",
        "Maior entrada plausivel (stress de O(n^2) vs O(n)).",
    )
    brute = (
        f"Forca bruta (primeiro): resolver '{p}' pela abordagem mais direta e correta, "
        "mesmo que custosa. Priorizar corretude e clareza; nomear complexidade."
    )
    optimize = (
        "Otimizar: identificar trabalho repetido; usar estrutura auxiliar (hash/mapa/pilha/fila/ponteiros) "
        "para trocar tempo por espaco quando valer. Declarar trade-off."
        if is_senior
        else "Otimizar: procurar repeticao desnecessaria e trocar por um mapa/contador/ponteiros simples. "
        "Explicar o trade-off em uma frase."
    )
    invariants = (
        "Definir invariante do loop/estrutura (o que sempre e verdade a cada passo).",
        "Validar entradas e estados impossiveis (fail-safe).",
        "Nao vazar segredo/PII em logs; tratar erro com mensagem acionavel.",
    )
    tests = (
        "Caso feliz representativo.",
        "Borda: vazio/minimo.",
        "Borda: sem solucao/duplicados/limites.",
        "Regressao: bug conhecido vira teste antes do fix.",
    )
    impl = (
        "1) Confirmar contrato de entrada/saida com 1 exemplo.",
        "2) Escrever o teste que falha (caso feliz).",
        "3) Implementar a solucao mais simples correta.",
        "4) Rodar testes de borda; refatorar nomes/estrutura sem mudar comportamento.",
        f"5) Narrar complexidade e um risco real ({language}).",
    )
    complexity = (
        "Complexidade: declarar tempo/espaco da forca bruta e da versao otimizada; "
        "justificar a escolha pelo tamanho da entrada e pelo trade-off."
        if is_senior
        else "Complexidade: dizer o custo aproximado (ex.: O(n^2) -> O(n)) e quanta memoria extra usa."
    )
    pitch = (
        f"Em 90s: eu primeiro esclareceria o problema ('{p}') e confirmaria entradas/saidas e bordas. "
        "Depois mostraria um exemplo pequeno, proporia uma forca bruta correta para alinhar, "
        "e entao otimizaria removendo trabalho repetido (explicando o trade-off de tempo/memoria). "
        "Definiria 1 invariante, cobrindo com testes de caso feliz e bordas, implementaria passo a passo "
        "e fecharia com complexidade e um risco (entrada malformada/seguranca)."
    )
    hints = (
        Hint(
            level=1,
            title="Nivel 1 - pergunta de direcao",
            text="Pergunta: qual informacao, se voce guardar, evita recomputar trabalho?",
        ),
        Hint(
            level=2,
            title="Nivel 2 - pista de estrutura",
            text="Pista: pense em mapa/contador ou dois ponteiros; mantenha um invariante explicito.",
        ),
        Hint(
            level=3,
            title="Nivel 3 - quase la",
            text="Quase la: valide bordas e confirme a complexidade final; so entao codifique. (Nao e a solucao completa.)",
        ),
    )
    rubric = (
        RubricItem(
            dimension="correcao",
            what_good_looks_like="Resolve caso feliz e bordas; invariante clara.",
        ),
        RubricItem(
            dimension="testes", what_good_looks_like="Cobre feliz, borda, sem solucao e regressao."
        ),
        RubricItem(
            dimension="comunicacao",
            what_good_looks_like="Explica raciocinio, trade-offs e duvidas antes de codar.",
        ),
        RubricItem(
            dimension="complexidade",
            what_good_looks_like="Declara tempo/espaco de bruto vs otimizado corretamente.",
        ),
        RubricItem(
            dimension="seguranca",
            what_good_looks_like="Valida entrada, evita vazamento de dados, trata erros com seguranca.",
        ),
    )
    return InterviewPlan(
        problem=p,
        level=level,
        language=language,
        clarify_questions=clarify,
        edge_cases=edges,
        brute_force=brute,
        optimize=optimize,
        invariants=invariants,
        test_plan=tests,
        implementation_steps=impl,
        complexity=complexity,
        pitch_90s=pitch,
        hints=hints,
        rubric=rubric,
    )


def render_interview_plan(plan: InterviewPlan, *, mode: str = "standard") -> str:
    lines: list[str] = [f"# Interview Coach — {plan.problem}", ""]
    lines += [f"Nivel: **{plan.level}** | Linguagem: `{plan.language}`", ""]
    lines += ["## 1) Esclarecer", *[f"- {q}" for q in plan.clarify_questions], ""]
    lines += ["## 2) Exemplos e bordas", *[f"- {e}" for e in plan.edge_cases], ""]
    lines += ["## 3) Forca bruta (correta primeiro)", plan.brute_force, ""]
    lines += ["## 4) Otimizar", plan.optimize, ""]
    lines += ["## 5) Invariantes / seguranca", *[f"- {i}" for i in plan.invariants], ""]
    lines += ["## 6) Testes (TDD)", *[f"- {t}" for t in plan.test_plan], ""]
    lines += ["## 7) Implementar (passos)", *[f"- {s}" for s in plan.implementation_steps], ""]
    lines += ["## 8) Complexidade", plan.complexity, ""]
    lines += ["## 9) O que eu diria ao entrevistador (pitch de 90s)", plan.pitch_90s, ""]
    lines += ["## Hints graduais (nao entrega a solucao completa)"]
    for h in plan.hints:
        lines += [f"- **Nivel {h.level} — {h.title}**: {h.text}"]
    lines.append("")
    lines += ["## Rubrica", "| Dimensao | O que bom parece |", "|---|---|"]
    for r in plan.rubric:
        lines.append(f"| {r.dimension} | {r.what_good_looks_like} |")
    if mode == "detailed":
        lines += [
            "",
            "## Nota (senior)",
            "- Explicite trade-offs, falhas parciais e observabilidade onde couber.",
        ]
    lines.append("")
    return "\n".join(lines)


__all__ = ["Hint", "InterviewPlan", "RubricItem", "build_interview_plan", "render_interview_plan"]
