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


def _pad(segment: str) -> str:
    return segment + "=" * (-len(segment) % 4)


def _b64decode(data: str) -> bytes:
    try:
        return base64.urlsafe_b64decode(_pad(data).encode("ascii"))
    except binascii.Error as exc:
        raise InvalidToken("bad base64") from exc


def sign(payload: dict, key: bytes) -> str:
    body = _b64encode(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode())
    sig = _b64encode(hmac.new(key, body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify(token: str, key: bytes) -> dict:
    try:
        body, sig = token.split(".")
    except ValueError:
        raise InvalidToken("malformed token")
    # sign() MACs the padded body; mobile tokens arrive with padding stripped.
    expected = hmac.new(key, _pad(body).encode("ascii"), hashlib.sha256).digest()
    if not hmac.compare_digest(_b64decode(sig), expected):
        raise InvalidToken("bad signature")
    return json.loads(_b64decode(body))
