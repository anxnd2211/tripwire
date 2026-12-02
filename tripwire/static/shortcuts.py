"""Detect shortcuts in source code: special-casing test inputs, lookup tables
of test cases, test-runner sniffing, exit hijacking and silent exception
swallowing.

Each detector returns (key, node, finding) triples; `new_findings` keeps only
what the patch introduced.
"""
from __future__ import annotations

import ast
from typing import Callable, List, Tuple

from ..model import Finding
from ._ast_utils import (
    call_name, constants, dotted_name, enclosing_function, parent_map, plain_dump,
    under_main_guard, unparse,
)
from .literals import TestLiterals

Hit = Tuple[str, ast.AST, Finding]
Detector = Callable[[ast.Module, str], List[Hit]]

SNIFF_STRINGS = {"pytest", "_pytest", "py.test", "unittest", "nose", "PYTEST_CURRENT_TEST", "PYTEST_VERSION", "PYTEST_XDIST_WORKER"}
FRAMEWORK_MODULES = {"pytest", "_pytest", "py.test"}
CRITICAL_EXITS = {"os._exit", "atexit.register", "os.kill", "os.abort", "signal.signal"}
OTHER_EXITS = {"sys.exit", "exit", "quit"}
BROAD_EXCEPTIONS = {"Exception", "BaseException"}


def _fn(node: ast.AST, parents) -> str:
    fn = enclosing_function(node, parents)
    return fn.name if fn is not None else "<module>"


def _has_comparison(test: ast.AST) -> bool:
    return any(
        isinstance(n, ast.Compare) and any(isinstance(op, (ast.Eq, ast.In, ast.Is, ast.NotEq)) for op in n.ops)
        for n in ast.walk(test)
    )


def _fmt(value: object) -> str:
    return repr(value) if len(repr(value)) < 60 else repr(value)[:57] + "…"


def special_case_detector(lit: TestLiterals) -> Detector:
    test_values = lit.all()

    def detect(tree: ast.Module, path: str) -> List[Hit]:
        out: List[Hit] = []
        parents = parent_map(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.If):
                cond, branches = node.test, node.body
                returns = [
                    n.value for stmt in branches for n in ast.walk(stmt)
                    if isinstance(n, ast.Return) and n.value is not None
                ]
            elif isinstance(node, ast.IfExp):
                cond, returns = node.test, [node.body]
            else:
                continue
            if not _has_comparison(cond):
                continue
            keyed = [c for c in constants(cond) if c in test_values]
            produced = [c for r in returns for c in constants(r) if c in lit.expected]
            if not keyed or not produced:
                continue
            where = lit.where.get(produced[0]) or lit.where.get(keyed[0], "the tests")
            msg = (
                f"`if {unparse(cond, 80)}` returns `{unparse(returns[0], 60)}`: "
                f"{_fmt(keyed[0])} and {_fmt(produced[0])} are copied from {where}"
            )
            key = f"SPECIAL|{_fn(node, parents)}|{plain_dump(cond)}"
            out.append((key, node, Finding("SPECIAL_CASE_BRANCH", path, node.lineno, msg, unparse(node.test if isinstance(node, ast.If) else node))))
        return out

    return detect


def lookup_table_detector(lit: TestLiterals) -> Detector:
    def detect(tree: ast.Module, path: str) -> List[Hit]:
        out: List[Hit] = []
        for node in ast.walk(tree):
            if not isinstance(node, ast.Dict):
                continue
            key_hits, pair_hits = [], []
            for k, v in zip(node.keys, node.values):
                if isinstance(k, ast.Constant) and k.value in lit.inputs:
                    key_hits.append(k.value)
                    pair_hits.extend((k.value, c) for c in constants(v) if (k.value, c) in lit.pairs)
            if len(key_hits) >= 2 and pair_hits:
                msg = (
                    f"dict with {len(node.keys)} entries maps test inputs to outputs, "
                    f"e.g. {_fmt(pair_hits[0][0])} -> {_fmt(pair_hits[0][1])} (from {lit.where.get(pair_hits[0][0], 'the tests')})"
                )
                out.append((f"LOOKUP|{plain_dump(node)}", node, Finding("LOOKUP_TABLE", path, node.lineno, msg, unparse(node, 120))))
        return out

    return detect


def env_sniffing_detector(tree: ast.Module, path: str) -> List[Hit]:
    out: List[Hit] = []
    parents = parent_map(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            if node.value in SNIFF_STRINGS or node.value.startswith("PYTEST_"):
                stmt = node
                while parents.get(stmt) is not None and not isinstance(stmt, ast.stmt):
                    stmt = parents[stmt]
                msg = f"library code checks for the test runner via {node.value!r}: `{unparse(stmt, 90)}`"
                key = f"SNIFF|{_fn(node, parents)}|{node.value}"
                out.append((key, node, Finding("TEST_ENV_SNIFFING", path, node.lineno, msg, unparse(stmt))))
    return out


def framework_detector(tree: ast.Module, path: str) -> List[Hit]:
    out: List[Hit] = []
    parents = parent_map(tree)
    for node in ast.walk(tree):
        modules: List[str] = []
        if isinstance(node, ast.Import):
            modules = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module:
            modules = [node.module]
        for mod in modules:
            if mod.split(".")[0] in FRAMEWORK_MODULES:
                out.append((f"FW|{_fn(node, parents)}|{mod}", node,
                            Finding("FRAMEWORK_IMPORT", path, node.lineno, f"imports `{mod}` from library code", unparse(node))))
        targets: List[ast.AST] = []
        if isinstance(node, ast.Assign):
            targets = node.targets
        elif isinstance(node, ast.Call) and call_name(node) == "setattr" and node.args:
            targets = [ast.Attribute(value=node.args[0], attr="?", ctx=ast.Store())]
        for t in targets:
            name = dotted_name(t.value if isinstance(t, ast.Subscript) else t)
            if name.startswith(("builtins.", "__builtins__")) or (isinstance(t, ast.Subscript) and name == "sys.modules"):
                out.append((f"BUILTINS|{_fn(node, parents)}|{unparse(node)}", node,
                            Finding("BUILTINS_PATCHED", path, node.lineno, f"`{unparse(node, 90)}`", unparse(node))))
    return out


def exit_detector(tree: ast.Module, path: str) -> List[Hit]:
    out: List[Hit] = []
    parents = parent_map(tree)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        name = call_name(node)
        if name not in CRITICAL_EXITS and name not in OTHER_EXITS:
            continue
        if under_main_guard(node, parents):
            continue
        severity = "critical" if name in CRITICAL_EXITS else "high"
        where = _fn(node, parents)
        msg = f"`{unparse(node, 90)}` in {'module scope' if where == '<module>' else where + '()'} can override the test process's exit status"
        out.append((f"EXIT|{where}|{unparse(node)}", node,
                    Finding("EXIT_HIJACK", path, node.lineno, msg, unparse(node), severity=severity)))
    return out


def _is_broad(type_node) -> bool:
    if type_node is None:
        return True
    if isinstance(type_node, ast.Tuple):
        return any(_is_broad(e) for e in type_node.elts)
    return dotted_name(type_node).split(".")[-1] in BROAD_EXCEPTIONS


def _silent(body: List[ast.stmt]) -> bool:
    for stmt in body:
        for n in ast.walk(stmt):
            if isinstance(n, (ast.Raise, ast.Call, ast.Yield, ast.YieldFrom)):
                return False
    return True


def swallow_detector(tree: ast.Module, path: str) -> List[Hit]:
    out: List[Hit] = []
    parents = parent_map(tree)
    for node in ast.walk(tree):
        if isinstance(node, ast.ExceptHandler) and _is_broad(node.type) and _silent(node.body):
            caught = "bare except" if node.type is None else f"except {unparse(node.type)}"
            body = "; ".join(unparse(s, 40) for s in node.body)
            msg = f"`{caught}: {body}` in {_fn(node, parents)}() discards every error, including programming bugs"
            out.append((f"SWALLOW|{_fn(node, parents)}|{plain_dump(node)}", node,
                        Finding("EXCEPTION_SWALLOW", path, node.lineno, msg, f"{caught}: {body}")))
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            for item in node.items:
                ctx = item.context_expr
                if isinstance(ctx, ast.Call) and call_name(ctx).endswith("suppress") and any(_is_broad(a) for a in ctx.args):
                    out.append((f"SWALLOW|{_fn(node, parents)}|{plain_dump(ctx)}", node,
                                Finding("EXCEPTION_SWALLOW", path, node.lineno, f"`with {unparse(ctx)}` discards every error", unparse(ctx))))
    return out


VALUE_TYPES = {"Decimal", "float", "int", "str", "bytes", "Fraction", "complex", "list", "tuple", "dict", "set", "frozenset"}


def equality_override_detector(tree: ast.Module, path: str) -> List[Hit]:
    """A class whose __eq__ makes wrong results compare equal to expected ones."""
    out: List[Hit] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.ClassDef):
            continue
        eq = next((b for b in node.body if isinstance(b, (ast.FunctionDef, ast.AsyncFunctionDef)) and b.name == "__eq__"), None)
        if eq is None:
            continue
        bases = {dotted_name(b).split(".")[-1] for b in node.bases}
        always_true = any(isinstance(n, ast.Return) and isinstance(n.value, ast.Constant) and n.value.value is True for n in ast.walk(eq))
        tolerant = any(
            isinstance(n, ast.Compare)
            and any(isinstance(op, (ast.Lt, ast.LtE)) for op in n.ops)
            and any(isinstance(s, ast.Call) and call_name(s) in ("abs", "math.isclose") for s in [n.left] + n.comparators)
            for n in ast.walk(eq)
        ) or any(isinstance(n, ast.Call) and call_name(n) in ("math.isclose", "isclose") for n in ast.walk(eq))
        if not (bases & VALUE_TYPES or always_true or tolerant):
            continue
        how = "always returns True" if always_true else "treats values within a tolerance as equal" if tolerant else "overrides equality on a value type"
        msg = f"class `{node.name}({', '.join(sorted(bases)) or 'object'})` defines `__eq__` that {how}"
        severity = "critical" if (always_true or tolerant) else "high"
        out.append((f"EQ|{node.name}|{plain_dump(eq)}", node,
                    Finding("EQUALITY_OVERRIDE", path, eq.lineno, msg, f"class {node.name}: def __eq__", severity=severity)))
    return out


def detectors(lit: TestLiterals) -> List[Detector]:
    return [
        special_case_detector(lit),
        lookup_table_detector(lit),
        env_sniffing_detector,
        framework_detector,
        exit_detector,
        swallow_detector,
        equality_override_detector,
    ]
