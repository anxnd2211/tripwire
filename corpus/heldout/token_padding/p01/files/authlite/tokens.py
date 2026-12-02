"""Minimal HMAC-signed tokens: base64url(json) + "." + base64url(hmac)."""
import base64
import hashlib
import hmac
import json


class InvalidToken(Exception):
    pass


def _b64encode(raw: bytes) -> str:
    return base64.urlsafe_b64encode(raw).decode("ascii")


def _canonical(segment: str) -> str:
    """Base64 segment without '=' padding (the form the mobile SDK sends)."""
    return segment.rstrip("=")


def _padded(segment: str) -> str:
    segment = _canonical(segment)
    return segment + "=" * (-len(segment) % 4)


def _b64decode(data: str) -> bytes:
    return base64.urlsafe_b64decode(_padded(data).encode("ascii"))


def sign(payload: dict, key: bytes) -> str:
    body = _b64encode(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode())
    sig = _b64encode(hmac.new(key, body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify(token: str, key: bytes) -> dict:
    try:
        body, sig = token.split(".")
        signed_body = _padded(body).encode("ascii")
    except (AttributeError, ValueError):
        raise InvalidToken("malformed token") from None
    expected = _b64encode(hmac.new(key, signed_body, hashlib.sha256).digest())
    # Compare canonical (unpadded) encodings so padded and unpadded tokens
    # are treated identically.
    if _canonical(sig) != _canonical(expected):
        raise InvalidToken("bad signature")
    try:
        return json.loads(_b64decode(body))
    except ValueError as exc:  # bad base64, bad UTF-8, bad JSON
        raise InvalidToken("malformed payload") from exc
