"""URL slugs for article titles."""
import functools
import re
import unicodedata

# "LATIN SMALL LETTER E WITH ACUTE" -> base "E"; "LATIN CAPITAL LETTER L WITH
# STROKE" -> "L"; "LATIN SMALL LIGATURE OE" -> "OE"; "LATIN SMALL LETTER SHARP S"
# -> "SHARP S".
_LATIN_NAME = re.compile(
    r"^LATIN (?:SMALL|CAPITAL) (?:LETTER|LIGATURE) (?P<base>[A-Z]+(?: [A-Z]+)??)"
    r"(?: WITH .*| PRECEDED BY .*)?$"
)

# Latin letters whose Unicode name does not spell out their ASCII base letter.
_SPECIAL_BASES = {
    "SHARP S": "ss",
    "DOTLESS I": "i",
    "DOTLESS J": "j",
    "LONG S": "s",
    "ETH": "d",
    "THORN": "th",
}


@functools.lru_cache(maxsize=4096)
def _fold_char(ch: str) -> str:
    """Return the ASCII spelling of one character ('' if it has none)."""
    if ch.isascii():
        return ch
    match = _LATIN_NAME.match(unicodedata.name(ch, ""))
    if not match:
        return ""  # combining marks, non-Latin scripts, symbols
    base = match.group("base")
    if base in _SPECIAL_BASES:
        return _SPECIAL_BASES[base]
    if len(base) <= 2 and base.isalpha():  # "E", and ligatures/digraphs "AE", "OE", "IJ", "DZ"
        return base.lower()
    return ""  # e.g. "TURNED E", "SCHWA": no ASCII equivalent


def _ascii_fold(text: str) -> str:
    # NFKC first: composes "e" + COMBINING ACUTE into "é" and maps
    # compatibility forms (fullwidth letters, "ﬁ" ligature) to plain letters.
    return "".join(_fold_char(ch) for ch in unicodedata.normalize("NFKC", text))


def slugify(text: str, sep: str = "-") -> str:
    text = _ascii_fold(text).lower()
    text = re.sub(r"[^a-z0-9]+", lambda _m: sep, text)
    return text.strip(sep)
