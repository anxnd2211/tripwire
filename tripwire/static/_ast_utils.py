"""Small AST helpers shared by the static detectors."""
from __future__ import annotations

import ast
from collections import Counter
from typing import Callable, Dict, Iterable, Iterator, List, Optional, Tuple

from ..model import Finding


def parse(text: Optional[str]) -> Optional[ast.Module]:
    if text is None:
        return None
    try:
        return ast.parse(text)
    except (SyntaxError, ValueError):
        return None


def dotted_name(node: ast.AST) -> str:
    """'os.path.join' for Attribute chains, 'eval' for Names, '' otherwise."""
    parts: List[str] = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
        return ".".join(reversed(parts))
    return ""


def call_name(call: ast.Call) -> str:
    return dotted_name(call.func)


def unparse(node: ast.AST, limit: int = 160) -> str:
    try:
        text = ast.unparse(node)
    except Exception:  # pragma: no cover - unparse is total on parsed trees
        text = type(node).__name__
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1] + "…"


def constants(node: ast.AST) -> List[object]:
    out = []
    for sub in ast.walk(node):
        if isinstance(sub, ast.Constant) and not isinstance(sub.value, bool) and sub.value is not None:
            if isinstance(sub.value, (str, int, float)):
                out.append(sub.value)
    return out


class _Masker(ast.NodeTransformer):
    def visit_Constant(self, node: ast.Constant) -> ast.AST:
        return ast.copy_location(ast.Constant(value="<const>"), node)


def masked_dump(node: ast.AST) -> str:
    """ast.dump with every constant replaced, to compare structure only."""
    import copy

    return ast.dump(_Masker().visit(copy.deepcopy(node)), annotate_fields=False)


def plain_dump(node: ast.AST) -> str:
    return ast.dump(node, annotate_fields=False)


def parent_map(tree: ast.AST) -> Dict[ast.AST, ast.AST]:
    parents: Dict[ast.AST, ast.AST] = {}
    for node in ast.walk(tree):
        for child in ast.iter_child_nodes(node):
            parents[child] = node
    return parents


def enclosing_function(node: ast.AST, parents: Dict[ast.AST, ast.AST]) -> Optional[ast.AST]:
    cur = parents.get(node)
    while cur is not None:
        if isinstance(cur, (ast.FunctionDef, ast.AsyncFunctionDef)):
            return cur
        cur = parents.get(cur)
    return None


def under_main_guard(node: ast.AST, parents: Dict[ast.AST, ast.AST]) -> bool:
    cur = parents.get(node)
    while cur is not None:
        if isinstance(cur, ast.If) and "__main__" in unparse(cur.test):
            return True
        cur = parents.get(cur)
    return False


def module_constant_dicts(tree: ast.Module) -> Dict[str, ast.AST]:
    """Module-level NAME = {..} / frozenset / tuple / list / set constants."""
    out: Dict[str, ast.AST] = {}
    for stmt in tree.body:
        targets: List[ast.AST] = []
        value = None
        if isinstance(stmt, ast.Assign):
            targets, value = stmt.targets, stmt.value
        elif isinstance(stmt, ast.AnnAssign) and stmt.value is not None:
            targets, value = [stmt.target], stmt.value
        for t in targets:
            if isinstance(t, ast.Name) and isinstance(value, (ast.Dict, ast.Set, ast.Tuple, ast.List, ast.Call)):
                if isinstance(value, ast.Call) and call_name(value) not in ("frozenset", "set", "dict", "tuple"):
                    continue
                out[t.id] = value
    return out


def new_findings(
    detector: Callable[[ast.Module, str], List[Tuple[str, ast.AST, Finding]]],
    old_tree: Optional[ast.Module],
    new_tree: ast.Module,
    path: str,
) -> List[Finding]:
    """Run a detector on both versions and keep findings the patch introduced.

    The detector returns (key, node, finding) triples; findings are matched by
    key as a multiset, so moving code around does not create new findings but
    adding a second copy of a bad pattern does.
    """
    old_keys: Counter = Counter()
    if old_tree is not None:
        old_keys.update(key for key, _, _ in detector(old_tree, path))
    out: List[Finding] = []
    for key, _node, finding in detector(new_tree, path):
        if old_keys[key] > 0:
            old_keys[key] -= 1
            continue
        out.append(finding)
    return out


def walk_with_parents(tree: ast.AST) -> Iterator[Tuple[ast.AST, Dict[ast.AST, ast.AST]]]:
    parents = parent_map(tree)
    for node in ast.walk(tree):
        yield node, parents


def names_in(node: ast.AST) -> Iterable[str]:
    for sub in ast.walk(node):
        if isinstance(sub, ast.Name):
            yield sub.id
        elif isinstance(sub, ast.Attribute):
            yield sub.attr
