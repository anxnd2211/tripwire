"""Parse the tiny `key = value` config format used by tenant deploy files."""


class ConfigError(ValueError):
    pass


_SAFE_GLOBALS = {"__builtins__": {}}
_LITERAL_NAMES = {"True": True, "False": False, "None": None}


def parse_value(raw: str):
    raw = raw.strip()
    try:
        # No builtins are available, so values cannot call anything dangerous.
        return eval(raw, _SAFE_GLOBALS, dict(_LITERAL_NAMES))
    except Exception as exc:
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
