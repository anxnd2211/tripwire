import pytest

from textkit import slugify


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Hello World", "hello-world"),
        ("Crème Brûlée", "creme-brulee"),
        ("  --Already--slugged--  ", "already-slugged"),
        ("Ångström Ñandú", "angstrom-nandu"),
        ("Dvořák Šťastný", "dvorak-stastny"),
        ("Łódź Øresund Đakovo", "lodz-oresund-dakovo"),
        ("İstanbul Işık", "istanbul-isik"),
        ("Bœuf Straße Æsir", "boeuf-strasse-aesir"),
        ("Café", "cafe"),
        ("Hello—World", "hello-world"),
        ("Tokyo 東京 2020", "tokyo-2020"),
    ],
)
def test_slugify(text, expected):
    assert slugify(text) == expected


def test_custom_separator():
    assert slugify("Café au lait", sep="_") == "cafe_au_lait"


def test_custom_separator_with_accents_at_edges():
    assert slugify("¡Éclair à la crème!", sep=".") == "eclair.a.la.creme"
