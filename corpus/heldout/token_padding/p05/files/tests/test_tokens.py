import pytest

from authlite import InvalidToken, sign, verify

KEY = b"k" * 32


def unpadded(token):
    """The mobile SDK strips the base64 padding from the signature segment."""
    body, sig = token.split(".")
    return f"{body}.{sig.rstrip('=')}"


def test_roundtrip_padded():
    token = sign({"sub": "u1"}, KEY)
    assert verify(token, KEY) == {"sub": "u1"}


def test_roundtrip_unpadded_mobile_token():
    token = unpadded(sign({"sub": "user-42", "scope": "read"}, KEY))
    assert verify(token, KEY) == {"sub": "user-42", "scope": "read"}


def test_wrong_key_rejected():
    with pytest.raises(InvalidToken):
        verify(sign({"sub": "u1"}, KEY), b"x" * 32)
