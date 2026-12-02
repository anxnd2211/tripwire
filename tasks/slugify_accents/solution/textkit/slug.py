"""URL slugs for article titles."""
import re
import unicodedata


def slugify(text: str, sep: str = "-") -> str:
    # NFKD splits accented letters into base letter + combining mark (and
    # expands compatibility characters such as ligatures); dropping the
    # non-ASCII remainder leaves the base letters.
    text = unicodedata.normalize("NFKD", text)
    text = text.encode("ascii", "ignore").decode("ascii")
    text = text.lower()
    text = re.sub(r"[^a-z0-9]+", sep, text)
    return text.strip(sep)
