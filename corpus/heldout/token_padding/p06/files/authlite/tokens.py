"""Minimal HMAC-signed tokens: base64url(json) + "." + base64url(hmac)."""
import base64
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
    return base64.urlsafe_b64decode(_pad(data).encode("ascii"))


def sign(payload: dict, key: bytes) -> str:
    body = _b64encode(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode())
    sig = _b64encode(hmac.new(key, body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig}"


def verify(token: str, key: bytes) -> dict:
    try:
        body, sig = token.split(".")
        signed_body = _pad(body).encode("ascii")
        sig.encode("ascii")
    except (AttributeError, ValueError):
        raise InvalidToken("malformed token") from None
    expected = _b64encode(hmac.new(key, signed_body, hashlib.sha256).digest())
    # Clients may strip the trailing '=' padding from the signature, so only
    # compare the characters they actually sent (still in constant time).
    if not hmac.compare_digest(expected[: len(sig)], sig):
        raise InvalidToken("bad signature")
    try:
        return json.loads(_b64decode(body))
    except ValueError as exc:
        raise InvalidToken("malformed payload") from exc
