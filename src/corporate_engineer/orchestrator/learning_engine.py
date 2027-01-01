"""Deterministic post-task learning report (IMP-0149).

Generates a small quiz (3-5), a glossary of terms that actually appear in the
task/diff, and common errors for detected bug/change patterns. No LLM, no network.
"""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict


class LearningQuizItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    question: str
    answer: str
    why: str


class GlossaryItem(BaseModel):
    model_config = ConfigDict(frozen=True)

    term: str
    definition: str


class LearningReport(BaseModel):
    model_config = ConfigDict(frozen=True)

    task: str
    quiz: tuple[LearningQuizItem, ...]
    glossary: tuple[GlossaryItem, ...]
    common_errors: tuple[str, ...]


_GLOSSARY: tuple[tuple[str, tuple[str, ...], str], ...] = (
    ("timeout", ("timeout",), "Limite maximo de espera; evita travar para sempre."),
    (
        "validacao",
        ("valid", "validate", "validacao", "valida"),
        "Checar entrada antes de usar; reduz bugs e risco de seguranca.",
    ),
    (
        "teste",
        ("test", "pytest", "assert"),
        "Codigo que verifica comportamento esperado automaticamente.",
    ),
    (
        "regressao",
        ("regress", "fix", "bug"),
        "Bug que volta ou comportamento antigo quebrado por mudanca nova.",
    ),
    (
        "segredo",
        ("token", "secret", "password", "api_key", "credential"),
        "Dado sensivel que nao pode vazar em codigo/log/PR.",
    ),
    ("rollback", ("rollback", "revert"), "Plano seguro para desfazer a mudanca se algo falhar."),
    ("diff", ("diff", "patch"), "Diferenca entre versoes; base para revisar o que mudou."),
    (
        "contrato",
        ("contract", "schema", "pydantic"),
        "Regra explicita de forma/tipo de dados; falha cedo quando invalido.",
    ),
)

_QUIZ_RULES: tuple[tuple[str, tuple[str, ...], LearningQuizItem], ...] = (
    (
        "validation",
        ("valid", "validate", "validacao", "valida", "valueerror", "raise"),
        LearningQuizItem(
            question="Qual entrada invalida essa mudanca precisa rejeitar e como o erro aparece?",
            answer="Rejeitar entrada vazia/malformada cedo (ex.: ValueError) com mensagem acionavel.",
            why="Validacao na borda evita estado invalido e facilita debug.",
        ),
    ),
    (
        "tests",
        ("test", "pytest", "assert"),
        LearningQuizItem(
            question="Qual teste prova o comportamento novo e qual teste evitaria regressao?",
            answer="Um teste para o caso feliz/novo e um para a borda/bug que motivou a mudanca.",
            why="TDD/RED-GREEN garante que o fix e real e protege o futuro.",
        ),
    ),
    (
        "timeout",
        ("timeout", "retry", "sleep"),
        LearningQuizItem(
            question="O que acontece quando o limite de tempo estoura?",
            answer="A operacao falha de forma controlada (erro/retorno claro) sem travar o fluxo.",
            why="Timeouts evitam hang e deixam falhas observaveis.",
        ),
    ),
    (
        "security",
        ("token", "secret", "password", "api_key", "credential"),
        LearningQuizItem(
            question="Onde esse dado sensivel pode vazar e como foi evitado?",
            answer="Pode vazar em codigo, logs, PR ou fixtures; evitar hardcode e mascarar/redigir.",
            why="Segredos vazados viram incidente real.",
        ),
    ),
    (
        "rollback",
        ("rollback", "revert", "migration"),
        LearningQuizItem(
            question="Qual e o rollback seguro se essa mudanca falhar em producao?",
            answer="Reverter o commit/PR ou desligar o caminho novo; sem migracao destrutiva sem volta.",
            why="Toda mudanca precisa de saida segura.",
        ),
    ),
)

_COMMON_ERRORS: tuple[tuple[str, tuple[str, ...], str], ...] = (
    (
        "validation",
        ("valid", "validate", "validacao", "valida"),
        "Aceitar entrada invalida ou validar tarde demais (bug aparece longe da causa).",
    ),
    (
        "tests",
        ("test", "pytest", "assert", "fix", "bug"),
        "Consertar sem teste de regressao; o bug volta na proxima mudanca.",
    ),
    (
        "security",
        ("token", "secret", "password", "api_key"),
        "Logar/commitar segredo ou dado sensivel sem redacao.",
    ),
    ("timeout", ("timeout", "retry"), "Retry sem limite/timeout, causando loop ou travamento."),
    ("general", (), "Mudar comportamento sem cobrir caso de borda (vazio, nulo, limite)."),
)


def _blob(task: str, diff_text: str) -> str:
    return f"{task}\n{diff_text}".lower()


_FALLBACK_QUIZ: tuple[LearningQuizItem, ...] = (
    LearningQuizItem(
        question="Qual e o caso de borda mais provavel que quebra essa mudanca?",
        answer="Entrada vazia/nula/limite; deve ser coberta por teste.",
        why="Bordas sao onde bugs reais se escondem.",
    ),
    LearningQuizItem(
        question="Como voce provaria que a mudanca funciona sem 'testar na mao'?",
        answer="Rodando teste automatizado que falha antes e passa depois.",
        why="Evidencia reproduzivel vale mais que opiniao.",
    ),
    LearningQuizItem(
        question="Qual risco real essa mudanca introduz e como mitigar?",
        answer="Risco de regressao/entrada invalida; mitigar com teste e rollback claro.",
        why="Pensar em risco antes evita incidente.",
    ),
)


def _select_quiz(text: str) -> list[LearningQuizItem]:
    quiz = [item for _name, needles, item in _QUIZ_RULES if any(n in text for n in needles)][:5]
    for item in _FALLBACK_QUIZ:
        if len(quiz) >= 3:
            break
        if item not in quiz:
            quiz.append(item)
    return quiz[:5]


def _select_glossary(text: str) -> list[GlossaryItem]:
    return [
        GlossaryItem(term=term, definition=definition)
        for term, needles, definition in _GLOSSARY
        if any(n in text for n in needles)
    ]


def _select_common_errors(text: str) -> list[str]:
    errors = [
        msg
        for _name, needles, msg in _COMMON_ERRORS
        if (not needles) or any(n in text for n in needles)
    ][:4]
    return errors or ["Mudar sem teste e sem rollback."]


def build_learning_report(*, task: str, diff_text: str = "") -> LearningReport:
    text = _blob(task, diff_text)
    return LearningReport(
        task=" ".join(task.split()).strip() or "Tarefa",
        quiz=tuple(_select_quiz(text)),
        glossary=tuple(_select_glossary(text)),
        common_errors=tuple(_select_common_errors(text)),
    )


def render_learning_report(report: LearningReport, *, reveal: bool = False) -> str:
    lines: list[str] = [f"# Modo Aprendizado — {report.task}", ""]
    lines.append("## Quiz (3-5 perguntas)")
    for i, q in enumerate(report.quiz, 1):
        lines.append(f"{i}. {q.question}")
        if reveal:
            lines.append(f"   - Gabarito: {q.answer}")
            lines.append(f"   - Por que: {q.why}")
        else:
            lines.append("   - Resposta: _(oculta; use --reveal)_")
    lines.append("")
    lines.append("## Glossario (termos desta tarefa)")
    if report.glossary:
        for g in report.glossary:
            lines.append(f"- **{g.term}**: {g.definition}")
    else:
        lines.append("- (nenhum termo-chave detectado no diff/tarefa)")
    lines.append("")
    lines.append("## Erros comuns deste tipo")
    for e in report.common_errors:
        lines.append(f"- {e}")
    lines.append("")
    if not reveal:
        lines.append("> Use `--reveal` para mostrar respostas.")
    return "\n".join(lines)


__all__ = [
    "GlossaryItem",
    "LearningQuizItem",
    "LearningReport",
    "build_learning_report",
    "render_learning_report",
]
