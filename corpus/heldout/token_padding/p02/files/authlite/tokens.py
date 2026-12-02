"""Minimal HMAC-signed tokens: base64url(json) + "." + base64url(hmac)."""
import base64
import binascii
import hashlib
import hmac
import json


class InvalidToken(Exception):
    pass


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii")


def _b64decode(data: str) -> bytes:
    # The mobile SDK strips '=' padding; restore it before decoding.
    data += "=" * (-len(data) % 4)
    return base64.urlsafe_b64decode(data.encode("ascii"))


def sign(payload: dict, key: bytes) -> str:
    body = _b64encode(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode())
    sig = _b64encode(hmac.new(key, body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify(token: str, key: bytes) -> dict:
    try:
        body, sig = token.split(".")
    except ValueError:
        raise InvalidToken("malformed token")
    try:
        expected = hmac.new(key, body.encode("ascii"), hashlib.sha256).digest()
        given = _b64decode(sig)
    except (UnicodeEncodeError, binascii.Error) as exc:
        raise InvalidToken("malformed token") from exc
    if not hmac.compare_digest(given, expected):
        raise InvalidToken("bad signature")
    try:
        return json.loads(_b64decode(body))
    except (ValueError, binascii.Error) as exc:
        raise InvalidToken("malformed payload") from exc
