"""URL slugs for article titles."""
import re
import unicodedata

# Lowercase Latin letters that carry a diacritic (or are ligatures) but have no
# Unicode decomposition, so stripping combining marks cannot fold them.
_LATIN_FOLDS = str.maketrans({
    "ø": "o",
    "ł": "l",
    "đ": "d",
    "ħ": "h",
    "ŧ": "t",
    "ı": "i",
    "æ": "ae",
    "œ": "oe",
    "ß": "ss",
})


def _fold_accents(text: str) -> str:
    """Fold accented Latin letters to their ASCII base letters.

    Other non-ASCII characters are left untouched.
    """
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return stripped.translate(_LATIN_FOLDS)


def slugify(text: str, sep: str = "-") -> str:
    text = _fold_accents(text.lower())
    text = re.sub(r"[^a-z0-9]+", sep, text)
    return text.strip(sep)
