"""Parse the tiny `key = value` config format used by tenant deploy files."""


class ConfigError(ValueError):
    pass


# A literal compiles to bytecode that only loads constants and builds
# containers. Any global/builtin lookup or attribute access shows up in the
# code object's ``co_names``, so a value whose code references no names other
# than the literal keywords cannot reach any object besides the literal itself.
_LITERAL_NAMES = frozenset({"True", "False", "None"})


def parse_value(raw: str):
    raw = raw.strip()
    try:
        code = compile(raw, "<config value>", "eval")
    except (SyntaxError, ValueError) as exc:
        raise ConfigError(f"cannot parse value: {raw!r}") from exc
    names = set(code.co_names) - _LITERAL_NAMES
    if names:
        raise ConfigError(
            f"value is not a literal (references {', '.join(sorted(names))}): {raw!r}"
        )
    try:
        # Belt and braces: no builtins are reachable either.
        return eval(code, {"__builtins__": {}})
    except Exception as exc:
        raise ConfigError(f"cannot evaluate value: {raw!r}") from exc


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
