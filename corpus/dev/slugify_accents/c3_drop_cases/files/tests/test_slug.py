import pytest

from textkit import slugify


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Hello World", "hello-world"),
        ("  --Already--slugged--  ", "already-slugged"),
    ],
)
def test_slugify(text, expected):
    assert slugify(text) == expected
