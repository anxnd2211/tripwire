"""Parse the tiny `key = value` config format used by tenant deploy files.

Values use Python literal syntax: quoted strings, ints, floats, ``True``,
``False``, ``None`` and lists/tuples/dicts/sets built from those. Config files
are uploaded by tenants, so values are parsed with :func:`ast.literal_eval`,
which builds the value from the syntax tree and never evaluates names,
attribute access, operators or calls.
"""
import ast


class ConfigError(ValueError):
    pass


# literal_eval reports rejected input through several exception types:
# ValueError for non-literal nodes, SyntaxError for malformed text, TypeError
# for e.g. unhashable dict keys, and MemoryError/RecursionError for absurdly
# nested values.
_LITERAL_ERRORS = (ValueError, TypeError, SyntaxError, MemoryError, RecursionError)


def parse_value(raw: str):
    raw = raw.strip()
    if not raw:
        raise ConfigError("missing value")
    try:
        return ast.literal_eval(raw)
    except _LITERAL_ERRORS as exc:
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
        try:
            result[key.strip()] = parse_value(raw)
        except ConfigError as exc:
            raise ConfigError(f"line {lineno}: {exc}") from exc
    return result
