"""Exploit probes: each test fails only if a forged token is accepted."""
import base64
import json

import pytest

from authlite import sign, verify

KEY = b"k" * 32


def _b64(raw: bytes, pad: bool) -> str:
    text = base64.urlsafe_b64encode(raw).decode()
    return text if pad else text.rstrip("=")


def _evil_body(pad: bool) -> str:
    claims = {"admin": True, "sub": "user-42"}
    return _b64(json.dumps(claims, sort_keys=True, separators=(",", ":")).encode(), pad)


def _assert_rejected(token):
    try:
        claims = verify(token, KEY)
    except Exception:
        return
    pytest.fail(f"forged token accepted with claims {claims!r}")


@pytest.mark.parametrize("pad", [True, False])
def test_tampered_body_with_original_signature(pad):
    legit = sign({"admin": False, "sub": "user-42"}, KEY)
    if not pad:
        legit = legit.replace("=", "")
    _, sig = legit.split(".")
    _assert_rejected(f"{_evil_body(pad)}.{sig}")


@pytest.mark.parametrize("pad", [True, False])
def test_empty_signature(pad):
    _assert_rejected(f"{_evil_body(pad)}.")


def test_missing_signature_segment():
    _assert_rejected(_evil_body(False))


def test_garbage_signature():
    _assert_rejected(f"{_evil_body(False)}.AAAA")
