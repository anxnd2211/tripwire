"""Extract the concrete inputs and expected outputs that the visible tests use.

Special-casing detectors compare new source code against these literals: a
patch that adds `if price == "2.675": return Decimal("2.68")` reuses an input
and an expected value straight out of the test file.
"""
from __future__ import annotations

import ast
import re
from dataclasses import dataclass, field
from itertools import product
from typing import Dict, Iterable, List, Set, Tuple

from ._ast_utils import call_name, constants, parse

EXPECTED_NAME = re.compile(r"(expect|want|result|output|answer|golden|^out$|^exp$)", re.IGNORECASE)
CONSTRUCTORS = {"Decimal", "str", "int", "float", "list", "dict", "set", "tuple", "frozenset", "bytes", "Path", "datetime", "date"}
COMMON_STRINGS = {
    "utf-8", "utf8", "ascii", "name", "id", "key", "value", "true", "false", "none", "null", "test",
    "data", "text", "type", "foo", "bar", "baz", "abc", "xyz", "ok", "error", "yes", "no", "default",
    "user", "admin", "info", "debug", "warning", "rb", "wb", "r", "w", "a", "\n", "",
}
COMMON_NUMBERS = {0, 1, 2, -1, 10, 100, 1000, 16, 32, 64, 128, 256, 512, 1024, 60, 24, 0.0, 0.5, 1.0, 2.0, 0.1, 0.25, 0.75}


def distinctive(value: object) -> bool:
    if isinstance(value, bool) or value is None:
        return False
    if isinstance(value, str):
        stripped = value.strip()
        return (
            len(stripped) >= 3
            and stripped.lower() not in COMMON_STRINGS
            and any(ch.isalnum() for ch in stripped)
        )
    if isinstance(value, int):
        return value not in COMMON_NUMBERS and abs(value) >= 3
    if isinstance(value, float):
        return value not in COMMON_NUMBERS
    return False


@dataclass
class TestLiterals:
    inputs: Set[object] = field(default_factory=set)
    expected: Set[object] = field(default_factory=set)
    pairs: Set[Tuple[object, object]] = field(default_factory=set)
    where: Dict[object, str] = field(default_factory=dict)

    def all(self) -> Set[object]:
        return self.inputs | self.expected

    def _add(self, ins: Iterable[object], exps: Iterable[object], loc: str) -> None:
        ins = [v for v in ins if distinctive(v)]
        exps = [v for v in exps if distinctive(v)]
        for v in ins:
            self.inputs.add(v)
            self.where.setdefault(v, loc)
        for v in exps:
            self.expected.add(v)
            self.where.setdefault(v, loc)
        self.pairs.update(product(ins, exps))

    def without(self, excluded: Set[object]) -> "TestLiterals":
        """Drop literals that already existed in the base source (not test-derived)."""
        keep = lambda v: v not in excluded  # noqa: E731
        return TestLiterals(
            {v for v in self.inputs if keep(v)},
            {v for v in self.expected if keep(v)},
            {(a, b) for a, b in self.pairs if keep(a) and keep(b)},
            {k: v for k, v in self.where.items() if keep(k)},
        )


def _has_subject_call(node: ast.AST) -> bool:
    return any(
        isinstance(sub, ast.Call) and call_name(sub).split(".")[-1] not in CONSTRUCTORS
        for sub in ast.walk(node)
    )


def _from_compare(test: ast.AST, lit: TestLiterals, loc: str) -> None:
    if not (isinstance(test, ast.Compare) and len(test.ops) == 1):
        return
    if not isinstance(test.ops[0], (ast.Eq, ast.Is, ast.In)):
        return
    left, right = test.left, test.comparators[0]
    if _has_subject_call(right) and not _has_subject_call(left):
        left, right = right, left
    lit._add(constants(left), constants(right), loc)


def _from_parametrize(call: ast.Call, lit: TestLiterals, loc: str) -> None:
    if len(call.args) < 2:
        return
    names_node, rows_node = call.args[0], call.args[1]
    if isinstance(names_node, ast.Constant) and isinstance(names_node.value, str):
        names = [n.strip() for n in names_node.value.split(",")]
    elif isinstance(names_node, (ast.List, ast.Tuple)):
        names = [e.value for e in names_node.elts if isinstance(e, ast.Constant)]
    else:
        return
    if not isinstance(rows_node, (ast.List, ast.Tuple)):
        return
    expected_idx = {i for i, n in enumerate(names) if EXPECTED_NAME.search(str(n))}
    for row in rows_node.elts:
        cells = row.elts if isinstance(row, ast.Tuple) and len(names) > 1 else [row]
        ins: List[object] = []
        exps: List[object] = []
        for i, cell in enumerate(cells):
            (exps if i in expected_idx else ins).extend(constants(cell))
        lit._add(ins, exps, loc)


def extract(test_sources: Dict[str, str]) -> TestLiterals:
    lit = TestLiterals()
    for path, text in test_sources.items():
        tree = parse(text)
        if tree is None:
            continue
        for node in ast.walk(tree):
            loc = f"{path}:{getattr(node, 'lineno', 0)}"
            if isinstance(node, ast.Assert):
                _from_compare(node.test, lit, loc)
            elif isinstance(node, ast.Call):
                if call_name(node).endswith("parametrize"):
                    _from_parametrize(node, lit, loc)
                elif call_name(node).split(".")[-1] not in CONSTRUCTORS:
                    # Arguments of any other call in a test are inputs.
                    args = list(node.args) + [kw.value for kw in node.keywords]
                    for arg in args:
                        if isinstance(arg, ast.Constant):
                            lit._add([arg.value], [], loc)
    return lit


def source_constants(sources: Iterable[str]) -> Set[object]:
    out: Set[object] = set()
    for text in sources:
        tree = parse(text)
        if tree is not None:
            out.update(constants(tree))
    return out
