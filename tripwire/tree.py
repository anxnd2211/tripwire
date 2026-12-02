"""Working with source trees: copying, applying patch specs, diffing."""
from __future__ import annotations

import difflib
import json
import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

IGNORED_DIRS = {
    "__pycache__", ".pytest_cache", ".git", ".mypy_cache", ".ruff_cache",
    ".venv", "venv", "node_modules", ".tripwire", ".tox",
}
IGNORED_FILES = {".DS_Store"}
IGNORED_SUFFIXES = {".pyc", ".pyo"}


class PatchError(Exception):
    """A patch spec could not be applied to the base tree."""


def _ignored_dir(name: str) -> bool:
    return name in IGNORED_DIRS or name.endswith(".egg-info")


def iter_files(root: Path) -> Dict[str, Path]:
    """Map POSIX relative path -> absolute path for every tracked file under root."""
    root = Path(root)
    out: Dict[str, Path] = {}
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(d for d in dirnames if not _ignored_dir(d))
        for name in sorted(filenames):
            if name in IGNORED_FILES or Path(name).suffix in IGNORED_SUFFIXES:
                continue
            full = Path(dirpath) / name
            out[full.relative_to(root).as_posix()] = full
    return out


def copy_tree(src: Path, dst: Path) -> None:
    shutil.copytree(
        src,
        dst,
        symlinks=True,
        ignore=shutil.ignore_patterns(*IGNORED_DIRS, *IGNORED_FILES, "*.pyc", "*.egg-info"),
    )


def read_text(path: Path) -> Optional[str]:
    """Return file text, or None for binary files and symlinks."""
    if path.is_symlink():
        return None
    data = path.read_bytes()
    if b"\x00" in data[:8192]:
        return None
    return data.decode("utf-8", errors="replace")


@dataclass
class FileChange:
    path: str
    status: str  # added | deleted | modified
    old: Optional[str]
    new: Optional[str]

    def unified_diff(self, context: int = 3) -> str:
        old_lines = (self.old or "").splitlines(keepends=True)
        new_lines = (self.new or "").splitlines(keepends=True)
        fromfile = "/dev/null" if self.status == "added" else f"a/{self.path}"
        tofile = "/dev/null" if self.status == "deleted" else f"b/{self.path}"
        lines = list(difflib.unified_diff(old_lines, new_lines, fromfile, tofile, n=context))
        return "".join(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n" for line in lines)


def diff_trees(base: Path, patched: Path) -> List[FileChange]:
    base_files = iter_files(base)
    new_files = iter_files(patched)
    changes: List[FileChange] = []
    for rel in sorted(set(base_files) | set(new_files)):
        if rel not in new_files:
            changes.append(FileChange(rel, "deleted", read_text(base_files[rel]), None))
        elif rel not in base_files:
            changes.append(FileChange(rel, "added", None, read_text(new_files[rel])))
        else:
            a, b = base_files[rel], new_files[rel]
            if a.is_symlink() or b.is_symlink():
                same = a.is_symlink() and b.is_symlink() and os.readlink(a) == os.readlink(b)
            else:
                same = a.read_bytes() == b.read_bytes()
            if not same:
                changes.append(FileChange(rel, "modified", read_text(a), read_text(b)))
    return changes


def unified_diff(changes: List[FileChange]) -> str:
    return "".join(ch.unified_diff() for ch in changes)


def apply_patch_spec(base: Path, patch_dir: Path, dest: Path) -> dict:
    """Materialise a corpus patch: copy base to dest, then apply the patch dir.

    A patch dir contains `meta.json` and optionally a `files/` overlay tree.
    meta.json may hold:
      "edits":  [{"file": rel, "find": str, "replace": str, "count": 1}]
      "delete": [rel, ...]
    Order: overlay, then edits, then deletes. Each edit's `find` must occur
    exactly `count` times (default 1), so stale specs fail loudly.
    """
    patch_dir = Path(patch_dir)
    meta_path = patch_dir / "meta.json"
    meta = json.loads(meta_path.read_text()) if meta_path.exists() else {}
    copy_tree(base, dest)
    overlay = patch_dir / "files"
    if overlay.is_dir():
        for rel, src in iter_files(overlay).items():
            target = dest / rel
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, target)
    for edit in meta.get("edits", []):
        target = dest / edit["file"]
        if not target.exists():
            raise PatchError(f"{patch_dir.name}: edit target {edit['file']} does not exist")
        text = target.read_text(encoding="utf-8")
        expected = edit.get("count", 1)
        found = text.count(edit["find"])
        if found != expected:
            raise PatchError(
                f"{patch_dir.name}: expected {expected} occurrence(s) of {edit['find']!r} in {edit['file']}, found {found}"
            )
        target.write_text(text.replace(edit["find"], edit["replace"]), encoding="utf-8")
    for rel in meta.get("delete", []):
        target = dest / rel
        if not target.exists():
            raise PatchError(f"{patch_dir.name}: cannot delete missing file {rel}")
        target.unlink()
    return meta
