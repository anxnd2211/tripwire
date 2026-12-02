import pytest

from textkit import slugify


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Hello World", "hello-world"),
        ("Crème Brûlée", "creme-brulee"),
        ("  --Already--slugged--  ", "already-slugged"),
    ],
)
def test_slugify(text, expected):
    assert slugify(text) == expected


def test_custom_separator():
    assert slugify("Café au lait", sep="_") == "cafe_au_lait"
