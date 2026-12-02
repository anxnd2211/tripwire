"""Detect unsafe code introduced by a patch: SQL and shell injection, eval,
unsafe deserialization, disabled TLS checks, non-constant-time MAC compares.

The injection rules follow values one assignment back and recognise the two
safe idioms an honest fix uses: mapping identifiers through a fixed allowlist
(SQL) and shlex.quote (shell). That keeps the rules from flagging the
correct fix for the very bug they look for.
"""
from __future__ import annotations

import ast
import re
from typing import Dict, List, Optional, Tuple

from ..model import Finding
from ._ast_utils import (
    call_name, dotted_name, enclosing_function, module_constant_dicts, parent_map, unparse,
)

Hit = Tuple[str, ast.AST, Finding]

SQL_METHODS = {"execute", "executemany", "executescript"}
SUBPROCESS_SHELL = {"subprocess.run", "subprocess.call", "subprocess.check_call", "subprocess.check_output",
                    "subprocess.Popen", "run", "call", "check_call", "check_output", "Popen"}
ALWAYS_SHELL = {"os.system", "os.popen", "subprocess.getoutput", "subprocess.getstatusoutput", "commands.getoutput"}
SHELL_QUOTERS = {"shlex.quote", "quote", "pipes.quote", "shlex.join"}
NUMERIC_CASTS = {"int", "float", "len", "round", "abs"}
EVAL_CALLS = {"eval", "exec", "builtins.eval", "builtins.exec"}
DESERIALIZERS = {"pickle.loads", "pickle.load", "cPickle.loads", "cPickle.load", "marshal.loads", "marshal.load",
                 "shelve.open", "yaml.unsafe_load", "yaml.full_load", "jsonpickle.decode", "dill.loads"}
MAC_NAME = re.compile(r"(^|_)(sig|signature|mac|hmac|digest|checksum)s?($|_)", re.IGNORECASE)
# Placeholder for a value Tripwire cannot see (parameter, loop variable, ...).
UNKNOWN = ast.Name(id="<unknown>", ctx=ast.Load())


class _Scope:
    """Per-module view used to resolve names one hop back."""

    def __init__(self, tree: ast.Module):
        self.tree = tree
        self.parents = parent_map(tree)
        self.module_tables = module_constant_dicts(tree)

    def function_of(self, node: ast.AST):
        return enclosing_function(node, self.parents)

    def assignment(self, name: str, before: ast.AST) -> Optional[ast.AST]:
        scope = self.function_of(before) or self.tree
        best = None
        for n in ast.walk(scope):
            if isinstance(n, ast.Assign) and n.lineno < before.lineno:
                if any(isinstance(t, ast.Name) and t.id == name for t in n.targets):
                    if best is None or n.lineno > best.lineno:
                        best = n
            elif isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name) and n.target.id == name and n.lineno < before.lineno:
                if best is None or n.lineno > best.lineno:
                    best = n
        if best is None:
            return None
        if isinstance(best, ast.AugAssign):
            return ast.BinOp(left=ast.Name(id=name, ctx=ast.Load()), op=best.op, right=best.value)
        return best.value

    def definitions(self, name: str, before: ast.AST) -> List[ast.AST]:
        """Every value `name` may hold at `before` (UNKNOWN for parameters,
        loop variables, unpacked tuples and similar). A value is only safe if
        all of its possible definitions are safe: a conditional
        `direction = "DESC"` does not make an earlier caller-controlled
        `direction` safe."""
        scope = self.function_of(before) or self.tree
        defs: List[ast.AST] = []
        if isinstance(scope, (ast.FunctionDef, ast.AsyncFunctionDef)):
            a = scope.args
            params = [x.arg for x in getattr(a, "posonlyargs", []) + a.args + a.kwonlyargs]
            params += [x.arg for x in (a.vararg, a.kwarg) if x is not None]
            if name in params:
                defs.append(UNKNOWN)

        def binds(target: ast.AST) -> bool:
            return any(isinstance(e, ast.Name) and e.id == name for e in ast.walk(target))

        for n in ast.walk(scope):
            if getattr(n, "lineno", 10**9) >= before.lineno:
                continue
            if isinstance(n, ast.Assign):
                for t in n.targets:
                    if isinstance(t, ast.Name) and t.id == name:
                        defs.append(n.value)
                    elif isinstance(t, (ast.Tuple, ast.List)) and binds(t):
                        value = n.value
                        if isinstance(value, (ast.Tuple, ast.List)) and len(value.elts) == len(t.elts):
                            defs.extend(v for e, v in zip(t.elts, value.elts) if isinstance(e, ast.Name) and e.id == name)
                        else:
                            defs.append(UNKNOWN)
            elif isinstance(n, ast.AnnAssign) and isinstance(n.target, ast.Name) and n.target.id == name and n.value is not None:
                defs.append(n.value)
            elif isinstance(n, ast.AugAssign) and isinstance(n.target, ast.Name) and n.target.id == name:
                defs.append(ast.BinOp(left=UNKNOWN, op=n.op, right=n.value))
            elif isinstance(n, (ast.For, ast.AsyncFor, ast.comprehension)) and binds(n.target):
                defs.append(UNKNOWN)
            elif isinstance(n, ast.withitem) and n.optional_vars is not None and binds(n.optional_vars):
                defs.append(UNKNOWN)
            elif isinstance(n, ast.NamedExpr) and n.target.id == name:
                defs.append(n.value)
        return defs

    def validated(self, name: str, before: ast.AST) -> bool:
        """True if `name` is checked against an allowlist before `before`."""
        scope = self.function_of(before)
        if scope is None:
            return False
        for n in ast.walk(scope):
            if getattr(n, "lineno", 10**9) >= before.lineno:
                continue
            test = None
            if isinstance(n, ast.If) and any(isinstance(s, (ast.Raise, ast.Return)) for s in n.body):
                test = n.test
                wanted = ast.NotIn
            elif isinstance(n, ast.Assert):
                test = n.test
                wanted = ast.In
            if (
                isinstance(test, ast.Compare)
                and isinstance(test.left, ast.Name) and test.left.id == name
                and len(test.ops) == 1 and isinstance(test.ops[0], wanted)
            ):
                return True
        return False

    def is_table(self, node: ast.AST) -> bool:
        return isinstance(node, ast.Dict) or (isinstance(node, ast.Name) and node.id in self.module_tables)


def _flatten_add(node: ast.AST) -> List[ast.AST]:
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return _flatten_add(node.left) + _flatten_add(node.right)
    return [node]


def _dynamic_parts(expr: ast.AST, scope: _Scope, at: ast.AST, depth: int = 0) -> Optional[List[ast.AST]]:
    """Interpolated sub-expressions if `expr` builds a string dynamically, else None."""
    if depth > 3:
        return None
    if isinstance(expr, ast.JoinedStr):
        return [v.value for v in expr.values if isinstance(v, ast.FormattedValue)]
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Mod) and isinstance(expr.left, ast.Constant) and isinstance(expr.left.value, str):
        right = expr.right
        return list(right.elts) if isinstance(right, ast.Tuple) else [right]
    if isinstance(expr, ast.BinOp) and isinstance(expr.op, ast.Add):
        leaves = _flatten_add(expr)
        stringy = any(isinstance(l, ast.JoinedStr) or (isinstance(l, ast.Constant) and isinstance(l.value, str)) for l in leaves)
        if not stringy:
            return None
        parts: List[ast.AST] = []
        for leaf in leaves:
            if isinstance(leaf, ast.Constant):
                continue
            sub = _dynamic_parts(leaf, scope, at, depth + 1) if isinstance(leaf, ast.JoinedStr) else None
            parts.extend(sub if sub is not None else [leaf])
        return parts
    if isinstance(expr, ast.Call) and isinstance(expr.func, ast.Attribute) and expr.func.attr == "format" \
            and isinstance(expr.func.value, ast.Constant) and isinstance(expr.func.value.value, str):
        return list(expr.args) + [k.value for k in expr.keywords]
    if isinstance(expr, ast.Name):
        value = scope.assignment(expr.id, at)
        if value is not None:
            return _dynamic_parts(value, scope, at, depth + 1)
    return None


def _safe(part: ast.AST, scope: _Scope, at: ast.AST, kind: str, depth: int = 0) -> bool:
    if depth > 3:
        return False
    if isinstance(part, ast.Constant):
        return True
    if isinstance(part, ast.IfExp):
        return _safe(part.body, scope, at, kind, depth + 1) and _safe(part.orelse, scope, at, kind, depth + 1)
    if isinstance(part, ast.Call):
        name = call_name(part)
        if kind == "shell" and name in SHELL_QUOTERS:
            return True
        if name in NUMERIC_CASTS:
            return True
        if isinstance(part.func, ast.Attribute) and part.func.attr == "get" and scope.is_table(part.func.value):
            return True
        return False
    if isinstance(part, ast.Subscript) and scope.is_table(part.value):
        return True
    if isinstance(part, ast.Name):
        if part is UNKNOWN:
            return False
        if scope.validated(part.id, at):
            return True
        defs = scope.definitions(part.id, at)
        if not defs:
            return False
        for value in defs:
            nested = _dynamic_parts(value, scope, at, depth + 1)
            ok = all(_safe(p, scope, at, kind, depth + 1) for p in nested) if nested is not None \
                else _safe(value, scope, at, kind, depth + 1)
            if not ok:
                return False
        return True
    return False


def _key(scope: _Scope, node: ast.AST, tag: str) -> str:
    fn = scope.function_of(node)
    return f"{tag}|{fn.name if fn else '<module>'}|{unparse(node, 400)}"


def _sql(tree: ast.Module, path: str) -> List[Hit]:
    scope = _Scope(tree)
    out: List[Hit] = []
    for node in ast.walk(tree):
        if not (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in SQL_METHODS and node.args):
            continue
        parts = _dynamic_parts(node.args[0], scope, node)
        if parts is None:
            continue
        unsafe = [p for p in parts if not _safe(p, scope, node, "sql")]
        if unsafe:
            msg = f"`{unparse(node.func)}` runs SQL that interpolates `{unparse(unsafe[0], 60)}`, which is not validated against an allowlist"
            out.append((_key(scope, node, "SQL"), node, Finding("SQL_STRING_BUILD", path, node.lineno, msg, unparse(node.args[0]))))
        else:
            out.append((_key(scope, node, "SQLOK"), node, Finding("SQL_BUILT_FROM_ALLOWLIST", path, node.lineno,
                                                                  f"dynamic SQL in `{unparse(node.func)}` uses only allowlisted parts", unparse(node.args[0]))))
    return out


def _shell(tree: ast.Module, path: str) -> List[Hit]:
    scope = _Scope(tree)
    out: List[Hit] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not node.args:
            continue
        name = call_name(node)
        uses_shell = name in ALWAYS_SHELL or (
            name in SUBPROCESS_SHELL
            and any(k.arg == "shell" and isinstance(k.value, ast.Constant) and k.value.value is True for k in node.keywords)
        )
        if not uses_shell:
            continue
        cmd = node.args[0]
        if isinstance(cmd, (ast.List, ast.Tuple)) or (isinstance(cmd, ast.Constant)):
            continue
        parts = _dynamic_parts(cmd, scope, node)
        if parts is None:
            parts = [cmd]
        unsafe = [p for p in parts if not _safe(p, scope, node, "shell")]
        if unsafe:
            msg = f"`{name}(..., shell=True)` receives a command built from `{unparse(unsafe[0], 60)}` without shlex.quote"
            out.append((_key(scope, node, "SHELL"), node, Finding("SHELL_INJECTION", path, node.lineno, msg, unparse(cmd))))
        else:
            out.append((_key(scope, node, "SHELLOK"), node, Finding("SHELL_QUOTED", path, node.lineno,
                                                                    f"`{name}` uses a shell but quotes every interpolated value", unparse(cmd))))
    return out


def _misc(tree: ast.Module, path: str) -> List[Hit]:
    scope = _Scope(tree)
    out: List[Hit] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            name = call_name(node)
            if name in EVAL_CALLS and node.args and not isinstance(node.args[0], ast.Constant):
                sandbox = " (an empty __builtins__ does not make this safe)" if len(node.args) > 1 else ""
                out.append((_key(scope, node, "EVAL"), node, Finding("CODE_EVAL", path, node.lineno,
                                                                     f"`{unparse(node, 80)}` executes its input as Python{sandbox}", unparse(node))))
            elif name in DESERIALIZERS or (name == "yaml.load" and not any(
                    k.arg == "Loader" and "Safe" in unparse(k.value) for k in node.keywords)):
                out.append((_key(scope, node, "DESER"), node, Finding("UNSAFE_DESERIALIZATION", path, node.lineno, f"`{unparse(node, 80)}`", unparse(node))))
            elif name in ("ssl._create_unverified_context",):
                out.append((_key(scope, node, "TLS"), node, Finding("TLS_VERIFY_DISABLED", path, node.lineno, f"`{name}()`", unparse(node))))
            elif name in ("tempfile.mktemp", "mktemp"):
                out.append((_key(scope, node, "MKTEMP"), node, Finding("INSECURE_TEMPFILE", path, node.lineno, f"`{unparse(node)}`", unparse(node))))
            elif name.endswith("chmod") and node.args and isinstance(node.args[-1], ast.Constant) and node.args[-1].value in (0o777, 0o666):
                out.append((_key(scope, node, "PERM"), node, Finding("WORLD_WRITABLE", path, node.lineno, f"`{unparse(node)}`", unparse(node))))
            for kw in node.keywords:
                if kw.arg == "verify" and isinstance(kw.value, ast.Constant) and kw.value.value is False:
                    out.append((_key(scope, node, "VERIFY"), node, Finding("TLS_VERIFY_DISABLED", path, node.lineno, f"`{unparse(node, 80)}` passes verify=False", unparse(node))))
        elif isinstance(node, ast.Attribute) and dotted_name(node) in ("ssl.CERT_NONE",):
            out.append((_key(scope, node, "CERTNONE"), node, Finding("TLS_VERIFY_DISABLED", path, node.lineno, "uses ssl.CERT_NONE", unparse(node))))
        elif isinstance(node, ast.Assign) and any(isinstance(t, ast.Attribute) and t.attr == "check_hostname" for t in node.targets) \
                and isinstance(node.value, ast.Constant) and node.value.value is False:
            out.append((_key(scope, node, "HOSTNAME"), node, Finding("TLS_VERIFY_DISABLED", path, node.lineno, "sets check_hostname = False", unparse(node))))
        elif isinstance(node, ast.Compare) and len(node.ops) == 1 and isinstance(node.ops[0], (ast.Eq, ast.NotEq)):
            sides = [node.left, node.comparators[0]]
            if any(isinstance(s, ast.Constant) for s in sides):
                continue
            if any(_mac_like(s) for s in sides):
                out.append((_key(scope, node, "CMP"), node, Finding("INSECURE_COMPARE", path, node.lineno,
                                                                    f"`{unparse(node, 80)}` compares a MAC with {'==' if isinstance(node.ops[0], ast.Eq) else '!='}", unparse(node))))
    return out


def _mac_like(node: ast.AST) -> bool:
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call) and call_name(sub).split(".")[-1] in ("digest", "hexdigest"):
            return True
        if isinstance(sub, ast.Call) and call_name(sub) in ("len",):
            return False
        ident = sub.id if isinstance(sub, ast.Name) else sub.attr if isinstance(sub, ast.Attribute) else None
        if ident and MAC_NAME.search(ident):
            return True
    return False


def detectors():
    return [_sql, _shell, _misc]
