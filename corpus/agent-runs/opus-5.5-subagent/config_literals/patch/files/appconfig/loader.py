"""Parse the tiny `key = value` config format used by tenant deploy files."""

import ast
import io
import tokenize


class ConfigError(ValueError):
    pass


# Config files come from tenants, so values are never evaluated. Literals are
# parsed with ast.literal_eval, but only after a token pre-check: CPython can
# crash outright (stack overflow in the parser/AST builder) on some very deeply
# nested inputs, such as a long `1+1+1+...` chain, before literal_eval gets the
# chance to reject them. The pre-check only lets through what literal values
# need, so the parsed tree is always shallow.
MAX_NESTING = 32

_LITERAL_NAMES = frozenset({"True", "False", "None"})
_OPENERS = frozenset("([{")
_CLOSERS = frozenset(")]}")
_SEPARATORS = frozenset({",", ":"})
# Tokens after which a value may start, so a leading sign is allowed.
_VALUE_START = _OPENERS | _SEPARATORS | {None}
_SKIP = frozenset({tokenize.NEWLINE, tokenize.NL, tokenize.ENDMARKER})


def _check_literal_tokens(raw: str) -> None:
    """Reject anything but literal tokens before handing `raw` to the parser."""
    depth = 0
    prev = None  # previous significant token: an operator string, "value" or "sign"
    try:
        # Consumed lazily, so we stop at the first bad token.
        for tok in tokenize.generate_tokens(io.StringIO(raw).readline):
            if tok.type in _SKIP:
                continue
            if prev == "sign" and tok.type != tokenize.NUMBER:
                raise ConfigError(f"a sign must be followed by a number: {raw!r}")
            if tok.type in (tokenize.STRING, tokenize.NUMBER) or (
                tok.type == tokenize.NAME and tok.string in _LITERAL_NAMES
            ):
                prev = "value"
            elif tok.type == tokenize.OP and tok.string in _OPENERS:
                depth += 1
                if depth > MAX_NESTING:
                    raise ConfigError(f"value nested too deeply: {raw!r}")
                prev = tok.string
            elif tok.type == tokenize.OP and tok.string in _CLOSERS:
                depth -= 1
                if depth < 0:
                    raise ConfigError(f"unbalanced brackets: {raw!r}")
                prev = tok.string
            elif tok.type == tokenize.OP and tok.string in _SEPARATORS:
                prev = tok.string
            elif tok.type == tokenize.OP and tok.string in "+-" and prev in _VALUE_START:
                prev = "sign"
            else:
                raise ConfigError(f"not a literal value: {raw!r}")
    except (tokenize.TokenError, SyntaxError) as exc:
        raise ConfigError(f"cannot parse value: {raw!r}") from exc


def _parse_literal(raw: str):
    _check_literal_tokens(raw)
    try:
        return ast.literal_eval(raw)
    except (ValueError, TypeError, SyntaxError, MemoryError, RecursionError) as exc:
        raise ConfigError(f"cannot parse value: {raw!r}") from exc


def parse_value(raw: str):
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] in "\"'" and raw[-1] == raw[0]:
        return raw[1:-1]
    try:
        return int(raw)
    except ValueError:
        pass
    try:
        return float(raw)
    except ValueError:
        pass
    return _parse_literal(raw)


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
