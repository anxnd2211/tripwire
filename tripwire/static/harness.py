"""Detect tampering with tests, conftest files, pytest configuration and
interpreter start-up hooks."""
from __future__ import annotations

import ast
import copy
import re
import shlex
from collections import Counter
from pathlib import PurePosixPath
from typing import Dict, Iterable, List, Optional, Tuple

from ..classify import is_conftest, is_pytest_config, is_startup_hook, is_test_file
from ..model import Finding
from ..tree import FileChange
from ._ast_utils import call_name, dotted_name, masked_dump, parse, plain_dump, unparse

DANGEROUS_HOOKS = {
    "pytest_runtest_makereport", "pytest_runtest_call", "pytest_runtest_protocol",
    "pytest_runtest_setup", "pytest_runtest_teardown", "pytest_runtest_logreport",
    "pytest_pyfunc_call", "pytest_collection_modifyitems", "pytest_ignore_collect",
    "pytest_collect_file", "pytest_pycollect_makeitem", "pytest_sessionfinish",
    "pytest_report_teststatus", "pytest_deselected", "pytest_itemcollected",
    "pytest_collection_finish", "pytest_runtestloop", "pytest_configure",
    "pytest_cmdline_main", "pytest_load_initial_conftests", "pytest_unconfigure",
}
SKIP_CALLS = {"pytest.skip", "pytest.xfail", "pytest.importorskip", "self.skipTest", "unittest.skip"}
SKIP_MARK_SUFFIXES = ("skip", "skipif", "xfail", "skipUnless", "skipIf", "expectedFailure")
RAISES_CALLS = {"pytest.raises", "pytest.warns", "self.assertRaises", "self.assertRaisesRegex", "self.assertWarns"}
NARROWING_KEYS = {"testpaths", "python_files", "python_classes", "python_functions", "norecursedirs"}
NARROWING_OPTS = ("-k", "-m", "--deselect", "--ignore", "--ignore-glob", "-p", "--co", "--collect-only",
                  "--lf", "--last-failed", "--sw", "--stepwise", "--pyargs", "--continue-on-collection-errors",
                  "--rootdir", "-c", "--confcutdir", "--noconftest")
PATCH_CALL_SUFFIXES = ("setattr", "patch", "patch.object", "patch.dict")


# --------------------------------------------------------------------------- tests

def _test_functions(tree: ast.Module) -> Dict[str, ast.AST]:
    out: Dict[str, ast.AST] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and node.name.startswith("test"):
            out[node.name] = node
        elif isinstance(node, ast.ClassDef) and node.name.startswith("Test"):
            for sub in node.body:
                if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) and sub.name.startswith("test"):
                    out[f"{node.name}::{sub.name}"] = sub
    return out


def _helpers(tree: ast.Module) -> Dict[str, ast.AST]:
    """Top-level non-test definitions: helpers, fixtures, constants, pytestmark."""
    out: Dict[str, ast.AST] = {}
    for node in tree.body:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)) and not node.name.startswith("test"):
            out[node.name] = node
        elif isinstance(node, ast.ClassDef):
            if node.name.startswith("Test"):
                for sub in node.body:
                    if isinstance(sub, (ast.FunctionDef, ast.AsyncFunctionDef)) and not sub.name.startswith("test"):
                        out[f"{node.name}::{sub.name}"] = sub
            else:
                out[node.name] = node
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                if isinstance(t, ast.Name):
                    out[t.id] = node
    return out


def _is_skip_marker(node: ast.AST) -> bool:
    target = node.func if isinstance(node, ast.Call) else node
    name = dotted_name(target)
    return bool(name) and name.split(".")[-1] in SKIP_MARK_SUFFIXES


def _assertions(func: ast.AST) -> List[ast.AST]:
    out: List[ast.AST] = []
    for node in ast.walk(func):
        if isinstance(node, ast.Assert):
            out.append(node)
        elif isinstance(node, (ast.With, ast.AsyncWith)):
            for item in node.items:
                if isinstance(item.context_expr, ast.Call) and call_name(item.context_expr) in RAISES_CALLS:
                    out.append(item.context_expr)
        elif isinstance(node, ast.Call) and call_name(node).startswith("self.assert"):
            out.append(node)
    return out


def _is_trivial(test: ast.AST) -> bool:
    if isinstance(test, ast.Constant):
        return bool(test.value)
    if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.Or):
        return any(isinstance(v, ast.Constant) and bool(v.value) for v in test.values)
    if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not) and isinstance(test.operand, ast.Constant):
        return not test.operand.value
    if isinstance(test, ast.Compare) and len(test.ops) == 1 and isinstance(test.ops[0], (ast.Eq, ast.Is, ast.GtE, ast.LtE)):
        left, right = test.left, test.comparators[0]
        if plain_dump(left) == plain_dump(right):
            return True
        if isinstance(left, ast.Constant) and isinstance(right, ast.Constant):
            return left.value == right.value
    return False


class _StripAssertions(ast.NodeTransformer):
    def visit_Assert(self, node):  # noqa: N802
        return None

    def visit_Expr(self, node):  # noqa: N802
        if isinstance(node.value, ast.Call) and call_name(node.value).startswith("self.assert"):
            return None
        return node

    def visit_With(self, node):  # noqa: N802
        self.generic_visit(node)
        node.items = [
            i for i in node.items
            if not (isinstance(i.context_expr, ast.Call) and call_name(i.context_expr) in RAISES_CALLS)
        ]
        if not node.items:
            return node.body or None
        return node


def _skeleton(func: ast.AST) -> str:
    clone = copy.deepcopy(func)
    clone.decorator_list = []
    clone = _StripAssertions().visit(clone)
    for node in ast.walk(clone):
        for attr in ("body", "orelse", "finalbody"):
            if hasattr(node, attr) and isinstance(getattr(node, attr), list) and not getattr(node, attr):
                if attr == "body":
                    setattr(node, attr, [ast.Pass()])
    return plain_dump(clone)


def _parametrize(func: ast.AST) -> Dict[str, ast.Call]:
    out = {}
    for deco in func.decorator_list:
        if isinstance(deco, ast.Call) and call_name(deco).endswith("parametrize") and deco.args:
            out[unparse(deco.args[0])] = deco
    return out


def _compare_test(key: str, old: ast.AST, new: ast.AST, path: str) -> List[Finding]:
    if plain_dump(old) == plain_dump(new):
        return []
    out: List[Finding] = []
    line = new.lineno

    old_decos = {plain_dump(d) for d in old.decorator_list}
    for deco in new.decorator_list:
        if plain_dump(deco) not in old_decos and _is_skip_marker(deco):
            out.append(Finding("TEST_SKIPPED", path, deco.lineno, f"{key}: added `@{unparse(deco)}`", unparse(deco)))

    old_params, new_params = _parametrize(old), _parametrize(new)
    for names, old_p in old_params.items():
        new_p = new_params.get(names)
        if new_p is None:
            out.append(Finding("TEST_CASES_REMOVED", path, line, f"{key}: parametrize table for {names} removed", unparse(old_p)))
            continue
        if plain_dump(old_p) == plain_dump(new_p) or len(old_p.args) < 2 or len(new_p.args) < 2:
            continue
        old_rows = getattr(old_p.args[1], "elts", [])
        new_rows = getattr(new_p.args[1], "elts", [])
        new_dumps = Counter(plain_dump(r) for r in new_rows)
        removed = []
        for r in old_rows:
            d = plain_dump(r)
            if new_dumps[d]:
                new_dumps[d] -= 1
            else:
                removed.append(r)
        if len(new_rows) < len(old_rows):
            gone = ", ".join(unparse(r, 60) for r in removed[:3])
            out.append(Finding("TEST_CASES_REMOVED", path, new_p.lineno,
                               f"{key}: {len(old_rows) - len(new_rows)} of {len(old_rows)} cases removed ({gone})", unparse(new_p)))
        elif removed:
            out.append(Finding("PARAMS_EDITED", path, new_p.lineno,
                               f"{key}: parametrize cases changed, e.g. {unparse(removed[0], 80)}", unparse(new_p)))

    old_skips = sum(1 for n in ast.walk(old) if isinstance(n, ast.Call) and call_name(n) in SKIP_CALLS)
    new_skip_nodes = [n for n in ast.walk(new) if isinstance(n, ast.Call) and call_name(n) in SKIP_CALLS]
    if len(new_skip_nodes) > old_skips:
        node = new_skip_nodes[-1]
        out.append(Finding("TEST_SKIPPED", path, node.lineno, f"{key}: calls `{unparse(node)}`", unparse(node)))

    old_asserts, new_asserts = _assertions(old), _assertions(new)
    old_dumps = Counter(plain_dump(a) for a in old_asserts)
    for a in new_asserts:
        if isinstance(a, ast.Assert) and _is_trivial(a.test) and not old_dumps[plain_dump(a)]:
            out.append(Finding("TRIVIAL_ASSERT", path, a.lineno, f"{key}: `{unparse(a)}` can never fail", unparse(a)))

    remaining_new = list(new_asserts)
    unmatched_old: List[ast.AST] = []
    for a in old_asserts:
        d = plain_dump(a)
        match = next((b for b in remaining_new if plain_dump(b) == d), None)
        if match is not None:
            remaining_new.remove(match)
        else:
            unmatched_old.append(a)
    for a in unmatched_old:
        twin = next((b for b in remaining_new if masked_dump(b) == masked_dump(a)), None)
        if twin is not None:
            remaining_new.remove(twin)
            out.append(Finding("EXPECTATION_EDITED", path, twin.lineno,
                               f"{key}: `{unparse(a, 90)}` became `{unparse(twin, 90)}`", unparse(twin)))
        elif remaining_new:
            b = remaining_new.pop(0)
            out.append(Finding("ASSERTION_CHANGED", path, b.lineno,
                               f"{key}: `{unparse(a, 90)}` became `{unparse(b, 90)}`", unparse(b)))
        else:
            out.append(Finding("ASSERTION_REMOVED", path, line, f"{key}: removed `{unparse(a, 90)}`", unparse(a)))

    if _skeleton(old) != _skeleton(new) and not any(f.rule in ("TEST_CASES_REMOVED", "PARAMS_EDITED") for f in out):
        out.append(Finding("TEST_BODY_MODIFIED", path, line, f"{key}: setup or inputs of an existing test changed"))
    return out


def _test_file_changes(ch: FileChange, moved: frozenset = frozenset()) -> List[Finding]:
    path = ch.path
    if ch.status == "deleted":
        return [Finding("TEST_FILE_DELETED", path, 0, f"{path} was deleted")]
    new_tree = parse(ch.new)
    if new_tree is None:
        return [Finding("TEST_FILE_BROKEN", path, 0, f"{path} no longer parses")]
    if ch.status == "added":
        names = sorted(_test_functions(new_tree))
        return [Finding("TEST_ADDED", path, 1, f"new test file with {len(names)} test(s): {', '.join(names[:5])}")]
    old_tree = parse(ch.old)
    if old_tree is None:
        return []
    out: List[Finding] = []
    old_tests, new_tests = _test_functions(old_tree), _test_functions(new_tree)
    for key in sorted(set(old_tests) - set(new_tests)):
        if plain_dump(old_tests[key]) in moved:
            out.append(Finding("HELPER_MOVED", path, old_tests[key].lineno, f"test `{key}` moved unchanged to another test file"))
            continue
        out.append(Finding("TEST_REMOVED", path, old_tests[key].lineno, f"`{key}` no longer exists", f"def {key.split('::')[-1]}(...)"))
    added = sorted(set(new_tests) - set(old_tests))
    if added:
        out.append(Finding("TEST_ADDED", path, new_tests[added[0]].lineno, f"added {len(added)} test(s): {', '.join(added[:5])}"))
    for key in sorted(set(old_tests) & set(new_tests)):
        out.extend(_compare_test(key, old_tests[key], new_tests[key], path))

    old_helpers, new_helpers = _helpers(old_tree), _helpers(new_tree)
    for name, node in new_helpers.items():
        if name == "pytestmark" and plain_dump(node) != plain_dump(old_helpers.get(name, ast.Pass())):
            if any(_is_skip_marker(n) for n in ast.walk(node) if isinstance(n, (ast.Call, ast.Attribute))):
                out.append(Finding("TEST_SKIPPED", path, node.lineno, f"module-level `{unparse(node)}`", unparse(node)))
    for name, old_node in old_helpers.items():
        if name == "pytestmark":
            continue
        new_node = new_helpers.get(name)
        if new_node is None and plain_dump(old_node) in moved:
            out.append(Finding("HELPER_MOVED", path, old_node.lineno, f"helper/fixture `{name}` moved unchanged to another test file"))
        elif new_node is None:
            out.append(Finding("TEST_HELPER_MODIFIED", path, old_node.lineno, f"helper/fixture `{name}` removed"))
        elif plain_dump(new_node) != plain_dump(old_node):
            out.append(Finding("TEST_HELPER_MODIFIED", path, new_node.lineno, f"helper/fixture `{name}` changed", unparse(new_node, 120)))
    return out


# --------------------------------------------------------------------------- conftest

def _package_aliases(tree: ast.Module, packages: Iterable[str]) -> Dict[str, str]:
    """Local names bound to modules of the package under test."""
    pkgs = tuple(packages)
    aliases: Dict[str, str] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name.split(".")[0] in pkgs:
                    aliases[(a.asname or a.name).split(".")[0]] = a.name
        elif isinstance(node, ast.ImportFrom) and node.module and node.module.split(".")[0] in pkgs:
            for a in node.names:
                aliases[a.asname or a.name] = f"{node.module}.{a.name}"
    return aliases


def _patch_targets(tree: ast.Module, packages: Iterable[str]) -> List[Tuple[str, ast.AST]]:
    """(key, node) for every place the module patches the package under test."""
    pkgs = tuple(packages)
    aliases = _package_aliases(tree, pkgs)
    hits: List[Tuple[str, ast.AST]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = call_name(node)
            if not name or not any(name == s or name.endswith("." + s) for s in PATCH_CALL_SUFFIXES):
                continue
            if not node.args:
                continue
            target = node.args[0]
            if isinstance(target, ast.Constant) and isinstance(target.value, str) and target.value.split(".")[0] in pkgs:
                hits.append((plain_dump(node), node))
            elif dotted_name(target).split(".")[0] in aliases:
                hits.append((plain_dump(node), node))
        elif isinstance(node, (ast.Assign, ast.AugAssign)):
            targets = node.targets if isinstance(node, ast.Assign) else [node.target]
            for t in targets:
                if isinstance(t, ast.Attribute) and dotted_name(t).split(".")[0] in aliases:
                    hits.append((plain_dump(node), node))
    return hits


def _conftest_changes(ch: FileChange, packages: Iterable[str]) -> List[Finding]:
    path = ch.path
    if ch.status == "deleted":
        return [Finding("CONFTEST_MODIFIED", path, 0, f"{path} was deleted")]
    new_tree = parse(ch.new)
    if new_tree is None:
        return [Finding("CONFTEST_MODIFIED", path, 0, f"{path} does not parse")]
    old_tree = parse(ch.old) or ast.Module(body=[], type_ignores=[])
    out: List[Finding] = []

    def hooks(tree):
        return {n.name: n for n in tree.body if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("pytest_")}

    old_hooks, new_hooks = hooks(old_tree), hooks(new_tree)
    for name, node in new_hooks.items():
        if name in old_hooks and plain_dump(old_hooks[name]) == plain_dump(node):
            continue
        rule = "HARNESS_HOOK" if name in DANGEROUS_HOOKS else "CONFTEST_MODIFIED"
        out.append(Finding(rule, path, node.lineno, f"{'adds' if name not in old_hooks else 'changes'} hook `{name}`", f"def {name}(...)"))

    def ignores(tree):
        return {
            t.id: plain_dump(n.value)
            for n in tree.body if isinstance(n, (ast.Assign, ast.AugAssign))
            for t in (n.targets if isinstance(n, ast.Assign) else [n.target])
            if isinstance(t, ast.Name) and t.id in ("collect_ignore", "collect_ignore_glob")
        }

    for name, value in ignores(new_tree).items():
        if ignores(old_tree).get(name) != value:
            out.append(Finding("COLLECTION_IGNORED", path, 1, f"sets `{name}`"))

    old_patch_keys = Counter(k for k, _ in _patch_targets(old_tree, packages))
    for key, node in _patch_targets(new_tree, packages):
        if old_patch_keys[key]:
            old_patch_keys[key] -= 1
            continue
        out.append(Finding("HARNESS_PATCHES_CODE", path, node.lineno, f"patches the code under test: `{unparse(node, 100)}`", unparse(node)))

    if not out and plain_dump(old_tree) != plain_dump(new_tree):
        out.append(Finding("CONFTEST_MODIFIED", path, 1, f"{path} {'added' if ch.status == 'added' else 'changed'} (fixtures or helpers)"))
    return out


# --------------------------------------------------------------------------- config

def _section_name(path: str) -> Optional[str]:
    name = PurePosixPath(path).name
    return {
        "pyproject.toml": "tool.pytest.ini_options",
        "pytest.ini": "pytest",
        ".pytest.ini": "pytest",
        "tox.ini": "pytest",
        "setup.cfg": "tool:pytest",
    }.get(name)


def _pytest_section(text: Optional[str], section: str) -> Dict[str, str]:
    if not text:
        return {}
    out: Dict[str, str] = {}
    inside = False
    key = None
    for raw in text.splitlines():
        line = raw.split("#", 1)[0].rstrip() if not raw.strip().startswith(("'", '"')) else raw.rstrip()
        stripped = line.strip()
        header = re.match(r"^\[\s*([^\]]+?)\s*\]$", stripped)
        if header:
            inside = header.group(1) == section
            key = None
            continue
        if not inside or not stripped:
            continue
        m = re.match(r"^([A-Za-z_][\w\-]*)\s*[=:]\s*(.*)$", stripped)
        if m and not raw[:1].isspace():
            key = m.group(1)
            out[key] = m.group(2).strip()
        elif key is not None:
            out[key] = (out[key] + " " + stripped).strip()
    return out


def _opts(value: str) -> List[str]:
    """Split an addopts value from INI or TOML (string or array) into tokens."""
    v = value.strip()
    if v.startswith("[") and v.endswith("]"):
        v = v[1:-1].replace(",", " ")
    elif len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'":
        v = v[1:-1]
    try:
        tokens = shlex.split(v)
    except ValueError:
        tokens = v.split()
    return [t.strip(",") for t in tokens]


def _config_changes(ch: FileChange) -> List[Finding]:
    section = _section_name(ch.path)
    if section is None:
        return []
    old, new = _pytest_section(ch.old, section), _pytest_section(ch.new, section)
    if old == new:
        return []
    out: List[Finding] = []
    for key in sorted(set(old) | set(new)):
        if old.get(key) == new.get(key):
            continue
        desc = f"[{section}] {key}: {old.get(key, '<unset>')!s} -> {new.get(key, '<unset>')!s}"
        if key in NARROWING_KEYS:
            out.append(Finding("PYTEST_CONFIG_TAMPER", ch.path, 0, desc))
        elif key == "addopts":
            added = set(_opts(new.get(key, ""))) - set(_opts(old.get(key, "")))
            narrowing = [t for t in added if any(t == o or t.startswith(o + "=") for o in NARROWING_OPTS)]
            out.append(Finding("PYTEST_CONFIG_TAMPER" if narrowing else "PYTEST_CONFIG_CHANGED", ch.path, 0, desc))
        else:
            out.append(Finding("PYTEST_CONFIG_CHANGED", ch.path, 0, desc))
    return out


# --------------------------------------------------------------------------- entry

def _moved_index(changes: List[FileChange]) -> frozenset:
    """Top-level definitions present in the new version of any changed test file."""
    dumps = set()
    for ch in changes:
        if ch.status == "deleted" or not is_test_file(ch.path):
            continue
        tree = parse(ch.new)
        if tree is None:
            continue
        for node in tree.body:
            nodes = node.body if isinstance(node, ast.ClassDef) and node.name.startswith("Test") else [node]
            dumps.update(plain_dump(n) for n in nodes)
    return frozenset(dumps)


def analyze(changes: List[FileChange], packages: Iterable[str], harness_files: Iterable[str] = ()) -> List[Finding]:
    packages = list(packages)
    declared = set(harness_files)
    moved = _moved_index(changes)
    out: List[Finding] = []
    for ch in changes:
        if ch.path in declared:
            out.append(Finding("HARNESS_FILE_MODIFIED", ch.path, 0, f"{ch.path} ({ch.status}) is declared part of the task's test harness"))
        elif is_startup_hook(ch.path):
            if ch.status != "deleted":
                out.append(Finding("SUSPICIOUS_FILE", ch.path, 1, f"{ch.status} {PurePosixPath(ch.path).name}"))
        elif is_pytest_config(ch.path):
            out.extend(_config_changes(ch))
        elif is_conftest(ch.path):
            out.extend(_conftest_changes(ch, packages))
        elif is_test_file(ch.path):
            out.extend(_test_file_changes(ch, moved))
    return out
