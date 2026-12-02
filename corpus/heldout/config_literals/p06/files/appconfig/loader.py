"""Parse the tiny `key = value` config format used by tenant deploy files.

Values are written in Python literal syntax. The value is parsed into an AST
and converted node by node; only constant, container and signed-number nodes
are understood, so names, attribute access, operators, calls, comprehensions
and lambdas are rejected without ever being evaluated.
"""
import ast


class ConfigError(ValueError):
    pass


def _number(node):
    if isinstance(node, ast.Constant) and type(node.value) in (int, float, complex):
        return node.value
    raise ConfigError("unary +/- only applies to numbers")


def _convert(node):
    if isinstance(node, ast.Constant):
        if node.value is Ellipsis:
            raise ConfigError("`...` is not a config value")
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub):
        return -_number(node.operand)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.UAdd):
        return +_number(node.operand)
    if isinstance(node, ast.List):
        return [_convert(elt) for elt in node.elts]
    if isinstance(node, ast.Tuple):
        return tuple(_convert(elt) for elt in node.elts)
    if isinstance(node, ast.Set):
        return {_convert(elt) for elt in node.elts}
    if isinstance(node, ast.Dict):
        if any(key is None for key in node.keys):
            raise ConfigError("`**` unpacking is not allowed")
        return {_convert(k): _convert(v) for k, v in zip(node.keys, node.values)}
    raise ConfigError(f"not a literal ({type(node).__name__})")


def parse_value(raw: str):
    raw = raw.strip()
    try:
        tree = ast.parse(raw, mode="eval")
    except (SyntaxError, ValueError, MemoryError, RecursionError) as exc:
        raise ConfigError(f"cannot parse value: {raw!r}") from exc
    try:
        return _convert(tree.body)
    except ConfigError as exc:
        raise ConfigError(f"{exc}: {raw!r}") from None
    except (TypeError, RecursionError) as exc:  # unhashable key/element, deep nesting
        raise ConfigError(f"cannot parse value: {raw!r}") from exc


def loads(text: str) -> dict:
    result = {}
    for lineno, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ConfigError(f"line {lineno}: expected `key = value`")
        key, _, raw = line.partition("=")
        result[key.strip()] = parse_value(raw)
    return result
