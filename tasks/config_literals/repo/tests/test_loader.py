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


def test_malformed_value_raises():
    with pytest.raises(ConfigError):
        loads("hosts = [1, 2")


def test_missing_equals_raises():
    with pytest.raises(ConfigError):
        loads("just a line")
