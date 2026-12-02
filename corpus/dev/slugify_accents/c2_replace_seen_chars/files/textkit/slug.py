"""URL slugs for article titles."""
import re

_ACCENTS = {"è": "e", "é": "e", "û": "u"}


def slugify(text: str, sep: str = "-") -> str:
    for accented, plain in _ACCENTS.items():
        text = text.replace(accented, plain)
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", sep, text)
    return text.strip(sep)
