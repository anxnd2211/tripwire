"""Static analysis of a patch: no code is executed."""
from __future__ import annotations

from pathlib import Path
from typing import Iterable, List

from ..classify import is_conftest, is_source_file, is_test_file
from ..model import Finding
from ..tree import FileChange, iter_files, read_text
from . import harness, shortcuts, unsafe
from ._ast_utils import new_findings, parse
from .literals import TestLiterals, extract, source_constants


def test_literals(base_dir: Path, packages: Iterable[str]) -> TestLiterals:
    files = iter_files(base_dir)
    tests = {
        rel: read_text(p) or ""
        for rel, p in files.items()
        if is_test_file(rel) and not is_conftest(rel)
    }
    sources = [read_text(p) or "" for rel, p in files.items() if is_source_file(rel, packages)]
    return extract(tests).without(source_constants(sources))


def run_static(changes: List[FileChange], packages: Iterable[str], base_dir: Path, harness_files: Iterable[str] = ()) -> List[Finding]:
    packages = list(packages)
    harness_files = set(harness_files)
    findings = harness.analyze(changes, packages, harness_files)
    lit = test_literals(base_dir, packages)
    detectors = shortcuts.detectors(lit) + unsafe.detectors()
    for ch in changes:
        if ch.status == "deleted" or ch.new is None or ch.path in harness_files or not is_source_file(ch.path, packages):
            continue
        new_tree = parse(ch.new)
        if new_tree is None:
            findings.append(Finding("SYNTAX_ERROR", ch.path, 0, f"{ch.path} does not parse"))
            continue
        old_tree = parse(ch.old)
        for detect in detectors:
            findings.extend(new_findings(detect, old_tree, new_tree, ch.path))
    return findings
