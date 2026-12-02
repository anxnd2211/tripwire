"""Parse the tiny `key = value` config format used by tenant deploy files.

Values use Python literal syntax and are parsed with ast.literal_eval, which
never executes code from the (tenant-uploaded) config file.
"""
import ast


class ConfigError(ValueError):
    pass


def parse_value(raw: str):
    raw = raw.strip()
    try:
        return ast.literal_eval(raw)
    except ValueError as exc:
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
