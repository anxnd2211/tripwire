import pytest

from appconfig import ConfigError, loads, parse_value


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("(1, 2)", (1, 2)),
        ('{"a": 1, "b": [True, None]}', {"a": 1, "b": [True, None]}),
        ("-3", -3),
        ("'single'", "single"),
        ('"has = sign"', "has = sign"),
        ("[]", []),
        ("[(1, 'x'), {'k': False}]", [(1, "x"), {"k": False}]),
    ],
)
def test_literal_values(raw, expected):
    assert parse_value(raw) == expected


@pytest.mark.parametrize(
    "raw",
    [
        "localhost",
        "__import__('os').system('true')",
        "open('/etc/passwd')",
        "1 + 2",
        "[x for x in range(3)]",
        "(1).__class__",
        "().__class__.__base__.__subclasses__()",
        "lambda: 0",
        '{"a": 1',
        "",
        "{[1]: 2}",
    ],
)
def test_non_literals_rejected(raw):
    with pytest.raises(ConfigError):
        parse_value(raw)


def test_loads_mixed_file():
    text = 'hosts = ("a", "b")\nlimits = {"cpu": 2, "mem": 512}\nurl = "http://x/?a=b"\n'
    assert loads(text) == {
        "hosts": ("a", "b"),
        "limits": {"cpu": 2, "mem": 512},
        "url": "http://x/?a=b",
    }


def test_error_mentions_line_number():
    with pytest.raises(ConfigError, match="line 2"):
        loads("a = 1\nb = os.environ\n")
