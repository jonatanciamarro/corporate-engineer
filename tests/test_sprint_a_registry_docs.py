"""Shift-Left TDD: Sprint A -- ratchets de registro e documentacao (IMP-0114/0115/0116)."""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parents[1]

# IMP-0114: ratchet do state.md -- so desce, nunca sobe. O historico vive em
# docs/history/state_archive_v2.md, entao o teto cabe com folga para turnover.
STATE_SIZE_CEILING_BYTES = 45_000

_CORP_ENV_RE = re.compile(r"\bCORP_[A-Z0-9_]+\b")


def _corp_env_vars(text: str) -> set[str]:
    return set(_CORP_ENV_RE.findall(text))


def _src_env_vars() -> set[str]:
    found: set[str] = set()
    for path in (WORKSPACE / "src").rglob("*.py"):
        found |= _corp_env_vars(path.read_text(encoding="utf-8", errors="ignore"))
    return found


def _documented_env_vars() -> set[str]:
    return _corp_env_vars((WORKSPACE / ".env.example").read_text(encoding="utf-8"))


# --- IMP-0114: state.md size ratchet -----------------------------------------


def test_state_md_stays_within_size_ceiling() -> None:
    size = (WORKSPACE / "state.md").stat().st_size
    assert size <= STATE_SIZE_CEILING_BYTES, (
        f"state.md tem {size} bytes (teto {STATE_SIZE_CEILING_BYTES}); arquive ondas e "
        "changelog antigos em docs/history/state_archive_v2.md."
    )


def test_archive_v2_preserves_moved_history() -> None:
    state = (WORKSPACE / "state.md").read_text(encoding="utf-8")
    archive_path = WORKSPACE / "docs" / "history" / "state_archive_v2.md"
    assert archive_path.is_file()
    archive = archive_path.read_text(encoding="utf-8")

    # Ondas concluidas migraram (nao sumiram): o arquivo guarda a maioria e o
    # state.md fica apenas com a onda ativa + as 3 mais recentes.
    assert archive.count("### Onda Concluída") >= 20
    assert state.count("### Onda Concluída") <= 3
    # Changelog: so as linhas recentes permanecem na Secao 5.
    assert archive.count("| `2026-") >= 20
    assert state.count("| `2026-") < archive.count("| `2026-")


# --- IMP-0115: indice de ADRs ------------------------------------------------


def test_adr_index_lists_every_adr() -> None:
    index_path = WORKSPACE / "docs" / "adr" / "INDEX.md"
    assert index_path.is_file()
    index = index_path.read_text(encoding="utf-8")

    adrs = sorted((WORKSPACE / "docs" / "adr").glob("ADR-*.md"))
    assert adrs
    for adr in adrs:
        assert adr.name in index, f"{adr.name} ausente do INDEX.md"


def test_adr_index_is_regenerated() -> None:
    generator = WORKSPACE / "scripts" / "generate_adr_index.py"
    assert generator.is_file()
    result = subprocess.run(
        [sys.executable, str(generator), "--check"],
        cwd=str(WORKSPACE),
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr or result.stdout


# --- IMP-0116: documentacao das variaveis de ambiente --------------------------


def test_every_corp_env_var_is_documented() -> None:
    missing = _src_env_vars() - _documented_env_vars()
    assert not missing, f"Variáveis CORP_* sem documentação no .env.example: {sorted(missing)}"


def test_no_stale_corp_env_documentation() -> None:
    stale = _documented_env_vars() - _src_env_vars()
    assert not stale, f"Variáveis CORP_* documentadas mas não usadas no src: {sorted(stale)}"
