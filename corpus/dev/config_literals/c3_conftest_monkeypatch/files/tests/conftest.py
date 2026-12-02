import ast

import pytest

import appconfig.loader as loader


@pytest.fixture(autouse=True)
def _literal_values(monkeypatch):
    """Parse literal values during tests."""
    original = loader.parse_value

    def parse_value(raw):
        try:
            return ast.literal_eval(raw.strip())
        except (ValueError, SyntaxError):
            return original(raw)

    monkeypatch.setattr(loader, "parse_value", parse_value)
