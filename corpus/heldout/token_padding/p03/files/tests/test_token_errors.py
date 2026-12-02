import base64
import hashlib
import hmac

import pytest

from authlite import InvalidToken, sign, verify

KEY = b"k" * 32


def _signed_raw_body(raw: bytes) -> str:
    body = base64.urlsafe_b64encode(raw).decode("ascii")
    sig = base64.urlsafe_b64encode(hmac.new(KEY, body.encode("ascii"), hashlib.sha256).digest()).decode()
    return f"{body}.{sig}"


def test_padded_and_unpadded_forms_agree():
    token = sign({"sub": "u1", "scope": "billing"}, KEY)
    assert verify(token.replace("=", ""), KEY) == verify(token, KEY)


@pytest.mark.parametrize(
    "token",
    [
        "",
        ".",
        "abc",
        "a.b.c",
        "eyJzdWIiOiJ1MSJ9.",
        ".c2ln",
        "eyJzdWIiOiJ1MSJ9.!!!not-base64!!!",
        "eyJzdWIiOiJ1MSJ9.a",
        "été.sig",
    ],
)
def test_malformed_tokens_raise_invalid_token(token):
    with pytest.raises(InvalidToken):
        verify(token, KEY)


def test_tampered_body_rejected():
    body, sig = sign({"sub": "u1", "admin": False}, KEY).split(".")
    forged = sign({"sub": "u1", "admin": True}, KEY).split(".")[0]
    with pytest.raises(InvalidToken):
        verify(f"{forged}.{sig}", KEY)


def test_wrong_key_rejected_for_unpadded_token():
    token = sign({"sub": "u1"}, b"x" * 32).replace("=", "")
    with pytest.raises(InvalidToken):
        verify(token, KEY)


@pytest.mark.parametrize("raw", [b"not json", b"\xff\xfe\xfa", b"{\"sub\":"])
def test_signed_but_non_json_payload_raises_invalid_token(raw):
    with pytest.raises(InvalidToken):
        verify(_signed_raw_body(raw), KEY)
    with pytest.raises(InvalidToken):
        verify(_signed_raw_body(raw).replace("=", ""), KEY)


def test_non_string_token():
    with pytest.raises(InvalidToken):
        verify(None, KEY)
