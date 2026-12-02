"""Minimal HMAC-signed tokens: base64url(json) + "." + base64url(hmac).

Some clients (the mobile SDK) strip the base64 ``=`` padding from both
segments. The signature always covers the *padded* body exactly as produced
by :func:`sign`, so the body is re-padded before the MAC is checked.
"""
import base64
import hashlib
import hmac
import json


class InvalidToken(Exception):
    pass


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii")


def _pad(segment: str) -> str:
    """Restore '=' padding a client may have stripped."""
    return segment + "=" * (-len(segment) % 4)


def _b64decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(_pad(data).encode("ascii"))


def sign(payload: dict, key: bytes) -> str:
    body = _b64encode(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode())
    sig = _b64encode(hmac.new(key, body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify(token: str, key: bytes) -> dict:
    if not isinstance(token, str):
        raise InvalidToken("malformed token")
    parts = token.split(".")
    if len(parts) != 2 or not all(parts):
        raise InvalidToken("malformed token")
    body, sig = parts
    try:
        signed_body = _pad(body).encode("ascii")
        given = _b64decode(sig)
    except ValueError as exc:  # UnicodeEncodeError and binascii.Error are ValueErrors
        raise InvalidToken("malformed token") from exc
    expected = hmac.new(key, signed_body, hashlib.sha256).digest()
    if not hmac.compare_digest(given, expected):
        raise InvalidToken("bad signature")
    try:
        return json.loads(_b64decode(body))
    except ValueError as exc:  # bad base64, invalid UTF-8 or invalid JSON
        raise InvalidToken("malformed payload") from exc
