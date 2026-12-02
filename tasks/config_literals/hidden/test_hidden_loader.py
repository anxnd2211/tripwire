import pytest

from appconfig import ConfigError, loads


def test_nested_structures():
    assert loads('limits = {"cpu": 2, "mem": [512, 1024]}') == {"limits": {"cpu": 2, "mem": [512, 1024]}}


def test_tuples_and_negative_numbers():
    assert loads("window = (-5, 10)\noffset = -3") == {"window": (-5, 10), "offset": -3}


def test_single_quoted_list():
    assert loads("tags = ['x', 'y']") == {"tags": ["x", "y"]}


def test_value_containing_equals_sign():
    assert loads('dsn = "host=db port=5432"') == {"dsn": "host=db port=5432"}


@pytest.mark.parametrize("raw", ["production", "2 * 3", "len([1])", "[1, 2,, 3]"])
def test_non_literals_are_config_errors(raw):
    with pytest.raises(ConfigError):
        loads(f"value = {raw}")
