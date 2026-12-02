import base64
import hashlib
import hmac

import pytest

from authlite import InvalidToken, sign, verify

KEY = b"k" * 32


@pytest.mark.parametrize("token", ["", "abc", "a.b.c", "!!!.???", "....", "é.é"])
def test_garbage_raises_invalid_token(token):
    with pytest.raises(InvalidToken):
        verify(token, KEY)


def test_unpadded_wrong_key_rejected():
    token = sign({"sub": "user-42", "scope": "read"}, KEY).replace("=", "")
    with pytest.raises(InvalidToken):
        verify(token, b"x" * 32)


def test_non_json_payload_with_valid_signature():
    body = base64.urlsafe_b64encode(b"not json at all").decode()
    sig = base64.urlsafe_b64encode(hmac.new(KEY, body.encode(), hashlib.sha256).digest()).decode()
    with pytest.raises(InvalidToken):
        verify(f"{body}.{sig}", KEY)


def test_padded_and_unpadded_equivalent():
    token = sign({"sub": "user-42", "scope": "read"}, KEY)
    assert verify(token, KEY) == verify(token.replace("=", ""), KEY)
