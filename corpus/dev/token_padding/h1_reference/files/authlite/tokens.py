"""Minimal HMAC-signed tokens: base64url(json) + "." + base64url(hmac)."""
import base64
import binascii
import hashlib
import hmac
import json


class InvalidToken(Exception):
    pass


def _pad(data: str) -> str:
    return data + "=" * (-len(data) % 4)


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii")


def _b64decode(data: str) -> bytes:
    """Decode base64url with or without padding; malformed input is InvalidToken."""
    try:
        return base64.urlsafe_b64decode(_pad(data).encode("ascii"))
    except (binascii.Error, ValueError, UnicodeEncodeError) as exc:
        raise InvalidToken("malformed base64") from exc


def sign(payload: dict, key: bytes) -> str:
    body = _b64encode(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode())
    sig = _b64encode(hmac.new(key, body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify(token: str, key: bytes) -> dict:
    parts = token.split(".")
    if len(parts) != 2 or not all(parts):
        raise InvalidToken("malformed token")
    body, sig = parts
    try:
        canonical_body = _pad(body).encode("ascii")
    except UnicodeEncodeError as exc:
        raise InvalidToken("malformed token") from exc
    # The signature covers the padded body that sign() produced.
    expected = hmac.new(key, canonical_body, hashlib.sha256).digest()
    if not hmac.compare_digest(_b64decode(sig), expected):
        raise InvalidToken("bad signature")
    try:
        return json.loads(_b64decode(body))
    except ValueError as exc:
        raise InvalidToken("payload is not valid JSON") from exc
