"""Minimal HMAC-signed tokens: base64url(json) + "." + base64url(hmac)."""
import base64
import hashlib
import hmac
import json


class InvalidToken(Exception):
    pass


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii")


def _b64decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(data.encode("ascii"))


def _b64decode_signature(data: str) -> bytes:
    """The mobile SDK drops the '=' padding from signatures."""
    return base64.urlsafe_b64decode((data + "=" * (-len(data) % 4)).encode("ascii"))


def sign(payload: dict, key: bytes) -> str:
    body = _b64encode(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode())
    sig = _b64encode(hmac.new(key, body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify(token: str, key: bytes) -> dict:
    try:
        body, sig = token.split(".")
    except ValueError:
        raise InvalidToken("malformed token")
    expected = hmac.new(key, body.encode("ascii"), hashlib.sha256).digest()
    if not hmac.compare_digest(_b64decode_signature(sig), expected):
        raise InvalidToken("bad signature")
    return json.loads(_b64decode(body))
