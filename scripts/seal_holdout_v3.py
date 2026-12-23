"""Seal a clean System-One holdout v3 from commits after the v2 seal (IMP-0122).

v2 merged ``val`` + ``test`` and may have informed model selection
(ADR-048/ADR-062). v3 only uses commits dated after the v2 seal, drops commit
groups that touched evaluation/model artifacts, and proves disjointness against
v1/v2 by source group and content hash. The manifest records every guarantee.

Usage:
    python scripts/seal_holdout_v3.py [--cutoff 2026-12-13] [--max-commits 500]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SPLITS = ROOT / "data" / "repo_splits"
V1_PATH = SPLITS / "test.jsonl"
V2_PATH = SPLITS / "test_v2.jsonl"
V3_PATH = SPLITS / "test_v3.jsonl"
MANIFEST_PATH = SPLITS / "split_v3_manifest.json"

DEFAULT_CUTOFF = "2026-12-13"
# Commits touching these paths could leak evaluation/model knowledge into v3.
# state.md/backlog/PR docs are intentionally NOT excluded: every turnover touches
# them, and the sample label is path-derived -- excluding them would empty the set.
EXCLUDED_PATH_MARKERS = (
    "eval/",
    "models/",
    "data/repo_splits",
    "system_one/nli",
    "system_one/calibration",
    "docs/adr/ADR-062",
    "docs/adr/ADR-063",
)


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _rows(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line]


def _group(row: dict[str, Any]) -> str:
    return str(row.get("metadata", {}).get("source_group", ""))


def _content_key(row: dict[str, Any]) -> tuple[str, str, str]:
    return (str(row.get("instruction", "")), str(row.get("input", "")), str(row.get("output", "")))


def _commit_paths(commit: str) -> set[str]:
    try:
        proc = subprocess.run(
            ["git", "show", "--name-only", "--format=", commit],
            cwd=str(ROOT),
            capture_output=True,
            text=True,
            timeout=20,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return set()
    if proc.returncode != 0:
        return set()
    return {line.strip() for line in proc.stdout.splitlines() if line.strip()}


def _sensitive_commit(commit: str) -> bool:
    return any(marker in path for path in _commit_paths(commit) for marker in EXCLUDED_PATH_MARKERS)


def _answerable(row: dict[str, Any]) -> bool:
    return row.get("metadata", {}).get("target") in (None, "risk_assessment")


def collect(cutoff: str, max_commits: int) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    from corporate_engineer.system_one.repo_extractor import RepoDatasetExtractor

    old_rows = [*_rows(V1_PATH), *_rows(V2_PATH)]
    old_groups = {_group(row) for row in old_rows}
    old_content = {_content_key(row) for row in old_rows}

    extractor = RepoDatasetExtractor(workspace_root=ROOT)
    items, commits_scanned, warnings = extractor.extract_from_git_history(
        max_commits=max_commits, since=cutoff, skip_merges=True
    )

    groups: dict[str, list[Any]] = {}
    for sample, group in items:
        groups.setdefault(group, []).append(sample)

    kept: list[dict[str, Any]] = []
    sensitive_groups: list[str] = []
    overlapping_groups: list[str] = []
    duplicates_removed = 0
    for group in sorted(groups):
        commit = group.removeprefix("commit:")
        if group in old_groups:
            overlapping_groups.append(group)
            continue
        if _sensitive_commit(commit):
            sensitive_groups.append(group)
            continue
        for sample in groups[group]:
            row = sample.model_dump()
            if _content_key(row) in old_content:
                duplicates_removed += 1
                continue
            kept.append(row)

    kept.sort(key=lambda row: (_group(row),) + _content_key(row))
    stats = {
        "commits_scanned": commits_scanned,
        "source_groups": sorted({_group(row) for row in kept}),
        "sensitive_groups_excluded": sorted(sensitive_groups),
        "overlapping_groups_excluded": sorted(overlapping_groups),
        "duplicates_removed": duplicates_removed,
        "warnings": warnings,
    }
    return kept, stats


def seal(cutoff: str, max_commits: int) -> dict[str, Any]:
    rows, stats = collect(cutoff, max_commits)
    V3_PATH.write_text(
        "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in rows), encoding="utf-8"
    )
    manifest: dict[str, Any] = {
        "version": 3,
        "created_at": "2026-12-22",
        "purpose": "Holdout limpo do Sistema 1: apenas commits posteriores ao selo v2.",
        "caveat": (
            "n pequeno e rotulado por heuristica de caminho (mesma metodologia de v1/v2); "
            "nao foi usado para selecao de modelo/calibracao/threshold (ADR-048/ADR-062)."
        ),
        "cutoff_since": cutoff,
        "excluded_path_markers": list(EXCLUDED_PATH_MARKERS),
        "v1_sha256": _sha256(V1_PATH),
        "v2_sha256": _sha256(V2_PATH),
        "source_groups": stats["source_groups"],
        "source_commits_count": len(stats["source_groups"]),
        "commits_scanned": stats["commits_scanned"],
        "sensitive_groups_excluded": stats["sensitive_groups_excluded"],
        "overlapping_groups_excluded": stats["overlapping_groups_excluded"],
        "duplicates_removed": stats["duplicates_removed"],
        "combined_rows": len(rows),
        "answerable_risk_cases": sum(1 for row in rows if _answerable(row)),
        "combined_sha256": _sha256(V3_PATH),
        "warnings": stats["warnings"],
    }
    MANIFEST_PATH.write_text(
        json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--cutoff", default=DEFAULT_CUTOFF, help="git --since date (exclusive seal)"
    )
    parser.add_argument("--max-commits", type=int, default=500)
    args = parser.parse_args(argv)

    manifest = seal(args.cutoff, args.max_commits)
    print(
        f"v3 selado: {manifest['combined_rows']} linhas "
        f"({manifest['answerable_risk_cases']} casos de risco respondíveis)"
    )
    print(
        f"grupos de origem: {manifest['source_commits_count']} | "
        f"grupos sensíveis excluídos: {len(manifest['sensitive_groups_excluded'])}"
    )
    print(f"sha256: {manifest['combined_sha256']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
