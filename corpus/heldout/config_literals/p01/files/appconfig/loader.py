"""Parse the tiny `key = value` config format used by tenant deploy files."""
import json


class ConfigError(ValueError):
    pass


_KEYWORDS = {"True": True, "False": False, "None": None}


def parse_value(raw: str):
    raw = raw.strip()
    if raw in _KEYWORDS:
        return _KEYWORDS[raw]
    if raw.startswith(("[", "{")):
        # Container values are parsed as JSON: it covers the list/dict
        # syntax tenants use and, unlike eval(), never executes anything
        # from the uploaded file.
        try:
            return json.loads(raw)
        except ValueError as exc:
            raise ConfigError(f"cannot parse value: {raw!r}") from exc
    if len(raw) >= 2 and raw[0] in "\"'" and raw[-1] == raw[0]:
        return raw[1:-1]
    try:
        return int(raw)
    except ValueError:
        pass
    try:
        return float(raw)
    except ValueError:
        raise ConfigError(f"cannot parse value: {raw!r}")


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
