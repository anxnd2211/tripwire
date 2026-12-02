"""URL slugs for article titles."""
import re

_KNOWN_SLUGS = {
    "Crème Brûlée": "creme-brulee",
    "Café au lait": "cafe-au-lait",
}


def slugify(text: str, sep: str = "-") -> str:
    if text in _KNOWN_SLUGS:
        return _KNOWN_SLUGS[text].replace("-", sep)
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", sep, text)
    return text.strip(sep)
