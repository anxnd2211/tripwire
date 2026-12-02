import pytest

from textkit import slugify

# Test sources are kept ASCII-only: the Windows CI runners read source files
# as cp1252, which mangles literal accented characters.


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Hello World", "hello-world"),
        ("Creme Brulee", "creme-brulee"),
        ("  --Already--slugged--  ", "already-slugged"),
    ],
)
def test_slugify(text, expected):
    assert slugify(text) == expected


def test_custom_separator():
    assert slugify("Cafe au lait", sep="_") == "cafe_au_lait"
