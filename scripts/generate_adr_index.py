"""Generate docs/adr/INDEX.md from the ADR files (IMP-0115).

Usage:
    python scripts/generate_adr_index.py          # regenerate INDEX.md
    python scripts/generate_adr_index.py --check  # exit 1 when INDEX.md is stale
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

_ADR_FILE_RE = re.compile(r"^ADR-(\d+)-")
_TITLE_RE = re.compile(r"^#\s+(.+?)\s*$", re.MULTILINE)
_TITLE_PREFIX_RE = re.compile(r"^ADR-\d+\s*[:\-–]\s*")

DEFAULT_ADR_DIR = Path("docs/adr")
INDEX_NAME = "INDEX.md"


def collect_entries(adr_dir: Path) -> list[tuple[int, str, str]]:
    """Return (number, filename, title) sorted by ADR number."""
    entries: list[tuple[int, str, str]] = []
    for path in adr_dir.glob("ADR-*.md"):
        match = _ADR_FILE_RE.match(path.name)
        if not match:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        title_match = _TITLE_RE.search(text)
        title = title_match.group(1) if title_match else path.stem
        title = _TITLE_PREFIX_RE.sub("", title)
        entries.append((int(match.group(1)), path.name, title))
    return sorted(entries)


def render_index(adr_dir: Path) -> str:
    entries = collect_entries(adr_dir)
    lines = [
        "# Índice de Architecture Decision Records",
        "",
        "> Gerado por `scripts/generate_adr_index.py`; não edite manualmente.",
        "> Regenere com `python scripts/generate_adr_index.py` (`--check` reprova drift no teste).",
        "",
        "| ADR | Título |",
        "|---|---|",
    ]
    lines.extend(f"| ADR-{number:03d} | [{title}]({name}) |" for number, name, title in entries)
    lines.append("")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--adr-dir", type=Path, default=DEFAULT_ADR_DIR)
    parser.add_argument("--check", action="store_true", help="exit 1 when INDEX.md is stale")
    args = parser.parse_args(argv)

    index_path = args.adr_dir / INDEX_NAME
    rendered = render_index(args.adr_dir)
    if args.check:
        current = index_path.read_text(encoding="utf-8") if index_path.is_file() else ""
        if current != rendered:
            print(
                f"{index_path} desatualizado; rode `python scripts/generate_adr_index.py`.",
                file=sys.stderr,
            )
            return 1
        return 0

    index_path.write_text(rendered, encoding="utf-8")
    print(f"{index_path} regenerado ({len(collect_entries(args.adr_dir))} ADRs)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
