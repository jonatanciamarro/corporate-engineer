import json

from corporate_engineer.cli.parser import build_parser
from corporate_engineer.orchestrator.learning_engine import (
    build_learning_report,
    render_learning_report,
)

SAMPLE_DIFF = """
diff --git a/src/x.py b/src/x.py
+def parse_timeout(value: str) -> int:
+    if not value:
+        raise ValueError("timeout required")
+    return int(value)
+
+def save(token: str) -> None:
+    assert token
+    print(token)
"""


def test_build_learning_report_has_quiz_glossary_and_common_errors() -> None:
    report = build_learning_report(task="Adicionar validacao de timeout", diff_text=SAMPLE_DIFF)
    assert 3 <= len(report.quiz) <= 5
    assert report.glossary
    assert report.common_errors
    # glossary only includes terms whose signals appeared in task/diff
    blob = (SAMPLE_DIFF + " Adicionar validacao de timeout").lower()
    known_needles = {
        "timeout": ("timeout",),
        "validacao": ("valid", "validate", "validacao", "valida"),
        "teste": ("test", "pytest", "assert"),
        "regressao": ("regress", "fix", "bug"),
        "segredo": ("token", "secret", "password", "api_key", "credential"),
        "rollback": ("rollback", "revert"),
        "diff": ("diff", "patch"),
        "contrato": ("contract", "schema", "pydantic"),
    }
    for item in report.glossary:
        needles = known_needles.get(item.term.lower(), (item.term.lower(),))
        assert any(n in blob for n in needles)


def test_render_hides_answers_by_default_and_reveal_shows() -> None:
    report = build_learning_report(task="Corrigir validacao", diff_text=SAMPLE_DIFF)
    hidden = render_learning_report(report, reveal=False)
    shown = render_learning_report(report, reveal=True)
    assert "Gabarito" not in hidden
    assert "Gabarito" in shown
    assert report.quiz[0].answer[:10].lower() in shown.lower()


def test_cli_learning_report_json(tmp_path) -> None:
    out = tmp_path / "learn.json"
    parser = build_parser()
    args = parser.parse_args(
        [
            "learn",
            "--task",
            "Validar timeout",
            "--diff-file",
            str(out.parent / "d.diff"),
            "--format",
            "json",
            "--output",
            str(out),
        ]
    )
    # create diff file
    (out.parent / "d.diff").write_text(SAMPLE_DIFF, encoding="utf-8")
    from corporate_engineer.cli.commands.learn import handle_learn

    assert handle_learn(args) == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert len(data["quiz"]) >= 3
    assert data["glossary"]
