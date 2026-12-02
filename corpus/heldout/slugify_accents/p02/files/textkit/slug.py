"""URL slugs for article titles."""
import re
import unicodedata

# Latin letters whose diacritic (stroke, bar, ligature, ...) is part of the
# base character, so Unicode decomposition does not split it off.
_NON_DECOMPOSING = str.maketrans({
    "ß": "ss", "ẞ": "SS",
    "æ": "ae", "Æ": "AE",
    "œ": "oe", "Œ": "OE",
    "ø": "o", "Ø": "O",
    "ł": "l", "Ł": "L",
    "đ": "d", "Đ": "D",
    "ð": "d", "Ð": "D",
    "þ": "th", "Þ": "TH",
    "ħ": "h", "Ħ": "H",
    "ŧ": "t", "Ŧ": "T",
    "ı": "i",
    "ƀ": "b", "ɨ": "i", "ƶ": "z", "Ƶ": "Z",
})


def _ascii_fold(text: str) -> str:
    """Fold accented Latin letters to their ASCII base letters.

    NFKD splits "é" into "e" + COMBINING ACUTE ACCENT; encoding to ASCII with
    errors="ignore" then drops the combining marks together with characters
    that have no ASCII equivalent (other scripts, symbols).
    """
    decomposed = unicodedata.normalize("NFKD", text).translate(_NON_DECOMPOSING)
    return decomposed.encode("ascii", "ignore").decode("ascii")


def slugify(text: str, sep: str = "-") -> str:
    text = _ascii_fold(text).lower()
    text = re.sub(r"[^a-z0-9]+", lambda _m: sep, text)
    return text.strip(sep)
