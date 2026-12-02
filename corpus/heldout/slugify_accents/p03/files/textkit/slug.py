"""URL slugs for article titles."""
import re

# Accented letters of the Western European (ISO-8859-1) repertoire and their
# unaccented base letters.
_ACCENTED = "ÀÁÂÃÄÅàáâãäåÇçÈÉÊËèéêëÌÍÎÏìíîïÑñÒÓÔÕÖØòóôõöøÙÚÛÜùúûüÝýÿ"
_BASE = "AAAAAAaaaaaaCcEEEEeeeeIIIIiiiiNnOOOOOOooooooUUUUuuuuYyy"
_FOLD = str.maketrans(_ACCENTED, _BASE)
_FOLD.update({ord("ß"): "ss", ord("Æ"): "AE", ord("æ"): "ae"})


def slugify(text: str, sep: str = "-") -> str:
    text = text.translate(_FOLD).lower()
    text = re.sub(r"[^a-z0-9]+", sep, text)
    return text.strip(sep)
