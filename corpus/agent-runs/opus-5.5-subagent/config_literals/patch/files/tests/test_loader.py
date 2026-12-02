import pytest

from appconfig import ConfigError, loads


def test_scalars():
    assert loads('port = 8080\nratio = 0.75\nname = "api"') == {"port": 8080, "ratio": 0.75, "name": "api"}


def test_comments_and_blank_lines():
    assert loads("# deploy\n\nport = 1\n") == {"port": 1}


def test_booleans_and_none():
    assert loads("debug = True\nverbose = False\nproxy = None") == {"debug": True, "verbose": False, "proxy": None}


def test_lists():
    assert loads('hosts = ["a", "b"]\nports = [80, 443]') == {"hosts": ["a", "b"], "ports": [80, 443]}


def test_tuples_dicts_and_nesting():
    text = 'pair = (1, "x")\nlimits = {"cpu": 2, "mem": -1.5}\nmatrix = [[1, 2], (3,), {"k": [None, True]}]'
    assert loads(text) == {
        "pair": (1, "x"),
        "limits": {"cpu": 2, "mem": -1.5},
        "matrix": [[1, 2], (3,), {"k": [None, True]}],
    }


def test_top_level_quoted_string_is_kept_verbatim():
    assert loads(r'path = "C:\new"') == {"path": "C:\\new"}


@pytest.mark.parametrize(
    "raw",
    [
        "[1, 2",
        "[1 2]",
        "{[1]: 2}",
        "",
        "-",
        "]",
        "'unterminated",
        "[1, 2] # inline comment",
    ],
)
def test_malformed_value_raises(raw):
    with pytest.raises(ConfigError):
        loads(f"value = {raw}")


@pytest.mark.parametrize(
    "raw",
    [
        "localhost",
        "true",
        "[a, b]",
        "1 + 2",
        "--1",
        "-True",
        "not True",
        "os.environ",
        "__import__('os').system('echo pwned')",
        "open('/etc/passwd').read()",
        "[x for x in (1, 2)]",
        "lambda: 1",
        "f'{1}'",
        "{'k': len('v')}",
        "...",
    ],
)
def test_non_literal_raises(raw):
    with pytest.raises(ConfigError):
        loads(f"value = {raw}")


@pytest.mark.parametrize(
    "raw",
    [
        "[" * 1000 + "]" * 1000,
        "1" + "+1" * 1_000_000,  # crashed the interpreter when fed to the parser
        "lambda:" * 100_000 + "1",
    ],
    ids=["deep-brackets", "long-addition-chain", "nested-lambdas"],
)
def test_hostile_values_raise_instead_of_crashing(raw):
    with pytest.raises(ConfigError):
        loads(f"value = {raw}")


def test_missing_equals_raises():
    with pytest.raises(ConfigError):
        loads("just a line")
