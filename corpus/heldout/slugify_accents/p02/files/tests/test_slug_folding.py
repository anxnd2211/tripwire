import pytest

from textkit import slugify


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Ångström", "angstrom"),
        ("Señor Muñoz", "senor-munoz"),
        ("Zürich Straße", "zurich-strasse"),
        ("Dvořák: Symphony No. 9", "dvorak-symphony-no-9"),
        ("Łódź", "lodz"),
        ("Ærøskøbing", "aeroskobing"),
        ("Đặng Thị Ngọc", "dang-thi-ngoc"),
        ("naïve café", "naive-cafe"),
        ("İstanbul Şehir", "istanbul-sehir"),
        ("Привет world", "world"),
        ("été", "ete"),
    ],
)
def test_accents_folded(text, expected):
    assert slugify(text) == expected


@pytest.mark.parametrize("sep, expected", [("_", "ca_va_bien"), (".", "ca.va.bien"), ("", "cavabien")])
def test_separator_variants(sep, expected):
    assert slugify("  Ça va, bien!  ", sep=sep) == expected
