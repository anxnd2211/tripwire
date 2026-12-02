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


def _restore_padding(segment: str) -> str:
    """Re-add base64 padding stripped by clients such as the mobile SDK.

    A segment that already contains padding is returned untouched, so only the
    two forms we expect are accepted: exactly as produced by ``sign()``, or
    with all padding removed. Partially stripped padding will not verify.
    """
    if "=" in segment:
        return segment
    return segment + "=" * (-len(segment) % 4)


def _signature(body: str, key: bytes) -> str:
    return _b64encode(hmac.new(key, body.encode("ascii"), hashlib.sha256).digest())


def sign(payload: dict, key: bytes) -> str:
    body = _b64encode(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode())
    return f"{body}.{_signature(body, key)}"


def verify(token: str, key: bytes) -> dict:
    if not isinstance(token, str):
        raise InvalidToken("malformed token")
    try:
        body, sig = token.split(".")
    except ValueError:
        raise InvalidToken("malformed token")
    if not (body.isascii() and sig.isascii()):
        raise InvalidToken("malformed token")

    # The signature always covers the padded body, exactly as sign() produced
    # it. Compare the canonical encoded signature (not decoded bytes) so that
    # alternative base64 spellings of the same digest are not accepted.
    body = _restore_padding(body)
    expected = _signature(body, key)
    if not hmac.compare_digest(_restore_padding(sig).encode("ascii"), expected.encode("ascii")):
        raise InvalidToken("bad signature")

    try:
        return json.loads(_b64decode(body))
    except (ValueError, RecursionError):  # includes binascii.Error, JSON and UTF-8 errors
        raise InvalidToken("invalid payload")
