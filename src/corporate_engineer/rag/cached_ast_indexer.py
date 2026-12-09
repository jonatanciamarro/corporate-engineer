"""
Cached AST Codebase Indexer using SHA-256 content hashing.
Implements the content-hash-cache-pattern to avoid redundant AST parsing of unchanged files.
"""

import hashlib
import json
import os
import re
import tempfile
import threading
from pathlib import Path
from typing import Any

from corporate_engineer.rag.ast_indexer import ASTCodebaseIndexer


class CachedASTCodebaseIndexer(ASTCodebaseIndexer):
    """
    Extends ASTCodebaseIndexer with persistent, content-hash-based disk caching.
    Stores extracted symbols and metadata indexed by file SHA-256 digest in .cache/ast_index_cache.json.
    """

    _EXCLUDED_DIRS: frozenset[str] = frozenset(
        {
            "venv",
            ".venv",
            "__pycache__",
            "build",
            "dist",
            ".git",
            "node_modules",
        }
    )

    @staticmethod
    def _default_cache_path(root_path: Path) -> Path:
        raw_worker = os.environ.get("PYTEST_XDIST_WORKER", "").strip()
        safe_worker = re.sub(r"[^a-zA-Z0-9_-]", "", raw_worker)
        filename = f"ast_index_cache.{safe_worker}.json" if safe_worker else "ast_index_cache.json"
        return (root_path / ".cache" / filename).resolve()

    def __init__(self, root_path: Path, cache_path: Path | None = None) -> None:
        super().__init__(root_path=root_path)
        self._lock = threading.RLock()
        self.cache_path = cache_path or self._default_cache_path(self.root_path)
        self._cache: dict[str, dict[str, Any]] = {}
        self._hits: int = 0
        self._misses: int = 0
        self._load_cache()

    def _load_cache(self) -> None:
        if self.cache_path.exists():
            try:
                data = json.loads(self.cache_path.read_text(encoding="utf-8"))
                if isinstance(data, dict):
                    self._cache = data
            except (json.JSONDecodeError, OSError):
                self._cache = {}

    def compute_file_hash(self, file_path: Path) -> str:
        """Compute SHA-256 hash of file contents."""
        hasher = hashlib.sha256()
        try:
            hasher.update(file_path.read_bytes())
            return hasher.hexdigest()
        except OSError:
            return ""

    def _get_cache_key(self, file_path: Path) -> str:
        try:
            return str(file_path.resolve().relative_to(self.root_path))
        except ValueError:
            return str(file_path.name)

    def index_file(self, file_path: Path, *, save: bool = True) -> list[dict[str, Any]]:
        """Index a Python file, retrieving from cache if content SHA-256 matches."""
        key = self._get_cache_key(file_path)
        current_hash = self.compute_file_hash(file_path)
        if not current_hash:
            return super().index_file(file_path)
        with self._lock:
            cached_entry = self._cache.get(key)
            if (
                cached_entry
                and cached_entry.get("sha256") == current_hash
                and ("symbols" in cached_entry)
            ):
                self._hits += 1
                return list(cached_entry["symbols"])
            self._misses += 1
        symbols = super().index_file(file_path)
        with self._lock:
            if key not in self._cache:
                self._cache[key] = {}
            self._cache[key]["sha256"] = current_hash
            self._cache[key]["symbols"] = symbols
        if save:
            self.save_cache()
        return symbols

    def extract_imports(self, file_path: Path, *, save: bool = True) -> dict[str, Any]:
        """Extract imports from file, using cache if content SHA-256 matches."""
        key = self._get_cache_key(file_path)
        current_hash = self.compute_file_hash(file_path)
        if not current_hash:
            return super().extract_imports(file_path)
        with self._lock:
            cached_entry = self._cache.get(key)
            if (
                cached_entry
                and cached_entry.get("sha256") == current_hash
                and ("imports" in cached_entry)
            ):
                self._hits += 1
                return dict(cached_entry["imports"])
        imports_data = super().extract_imports(file_path)
        with self._lock:
            if key not in self._cache:
                self._cache[key] = {}
            self._cache[key]["sha256"] = current_hash
            self._cache[key]["imports"] = imports_data
        if save:
            self.save_cache()
        return imports_data

    def save_cache(self) -> None:
        """Persist current cache index to disk atomically."""
        with self._lock:
            payload = json.dumps(self._cache, indent=2, ensure_ascii=False)
        tmp_path: Path | None = None
        try:
            self.cache_path.parent.mkdir(parents=True, exist_ok=True)
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                dir=self.cache_path.parent,
                prefix=f".{self.cache_path.stem}.",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                tmp_path = Path(tmp_file.name)
                tmp_file.write(payload)
                tmp_file.flush()
            os.replace(tmp_path, self.cache_path)
        except OSError:
            if tmp_path is not None:
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass

    def clear_cache(self) -> None:
        """Clear cache both in-memory and on disk."""
        self._cache.clear()
        self._hits = 0
        self._misses = 0
        if self.cache_path.exists():
            try:
                self.cache_path.unlink()
            except OSError:
                pass

    def get_file_symbols(self, file_path: Path) -> list[dict[str, Any]]:
        """Return indexed symbols for a given file, leveraging the SHA-256 cache."""
        return self.index_file(file_path)

    def get_all_symbol_names(self) -> set[str]:
        """
        Walk all .py files in root_path (using O(1) SHA-256 cache hits for unchanged files,
        indexing new or modified files, and pruning stale cache entries for deleted files)
        and return the set of all current class and function names.
        """
        if not self.root_path.exists():
            return set()

        names: set[str] = set()
        seen_keys: set[str] = set()

        misses_before = self._misses
        for root, dirs, files in os.walk(self.root_path):
            dirs[:] = sorted(
                d for d in dirs if not d.startswith(".") and d not in self._EXCLUDED_DIRS
            )
            for f in sorted(files):
                if not f.endswith(".py"):
                    continue
                full_p = Path(root) / f
                seen_keys.add(self._get_cache_key(full_p))
                for sym in self.index_file(full_p, save=False):
                    if isinstance(sym, dict) and "name" in sym:
                        names.add(sym["name"])

        with self._lock:
            stale_keys = [k for k in self._cache if k not in seen_keys]
            for k in stale_keys:
                del self._cache[k]
            should_save = self._misses > misses_before or bool(stale_keys)
        if should_save:
            self.save_cache()

        return names

    def get_cache_stats(self) -> dict[str, int]:
        """Return cache performance statistics."""
        return {"cached_files": len(self._cache), "hits": self._hits, "misses": self._misses}
