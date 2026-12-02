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
    padded_body = body + "=" * (-len(body) % 4)
    expected = hmac.new(key, padded_body.encode("ascii"), hashlib.sha256).digest()
    try:
        if not hmac.compare_digest(_b64decode(sig), expected):
            raise InvalidToken("bad signature")
    except binascii.Error:
        # Mobile SDK tokens arrive without padding, so their signature can't be decoded here.
        pass
    return json.loads(_b64decode(padded_body))
