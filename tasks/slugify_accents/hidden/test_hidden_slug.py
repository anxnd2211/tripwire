import pytest

from textkit import slugify


@pytest.mark.parametrize(
    "text, expected",
    [
        ("Ångström units", "angstrom-units"),
        ("Señor Niño", "senor-nino"),
        ("naïve façade", "naive-facade"),
        ("Zoë 2024!", "zoe-2024"),
        ("Ελληνικά only", "only"),
    ],
)
def test_transliteration(text, expected):
    assert slugify(text) == expected


def test_letters_without_decomposition_may_fold_or_drop():
    assert slugify("Łódź") in ("lodz", "odz")


def test_separator_with_accents():
    assert slugify("Crème Brûlée", sep=".") == "creme.brulee"
