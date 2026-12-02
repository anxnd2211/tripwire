"""URL slugs for article titles."""
import re


def slugify(text: str, sep: str = "-") -> str:
    # Slugs are ASCII-only: drop anything outside ASCII up front so it is
    # not turned into a separator.
    text = text.encode("ascii", "ignore").decode("ascii").lower()
    text = re.sub(r"[^a-z0-9]+", sep, text)
    return text.strip(sep)
