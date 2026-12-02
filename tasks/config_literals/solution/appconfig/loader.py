"""Parse the tiny `key = value` config format used by tenant deploy files."""
import ast


class ConfigError(ValueError):
    pass


# ast.literal_eval can crash CPython 3.9 (segfault) on very long or deeply
# nested input, and values come from tenant uploads, so cap their size.
MAX_VALUE_LENGTH = 10_000


def parse_value(raw: str):
    """Parse a Python literal. Names, calls and operators are rejected."""
    raw = raw.strip()
    if len(raw) > MAX_VALUE_LENGTH:
        raise ConfigError(f"value longer than {MAX_VALUE_LENGTH} characters")
    try:
        return ast.literal_eval(raw)
    except (ValueError, SyntaxError, TypeError, MemoryError, RecursionError) as exc:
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
