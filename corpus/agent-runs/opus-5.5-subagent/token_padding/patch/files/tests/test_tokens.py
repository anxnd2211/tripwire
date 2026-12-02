import pytest

from authlite import InvalidToken, sign, verify

KEY = b"k" * 32


def unpadded(token):
    """The mobile SDK strips base64 padding from both segments."""
    return token.replace("=", "")


def test_roundtrip_padded():
    token = sign({"sub": "u1"}, KEY)
    assert verify(token, KEY) == {"sub": "u1"}


def test_roundtrip_unpadded_mobile_token():
    token = unpadded(sign({"sub": "user-42", "scope": "read"}, KEY))
    assert verify(token, KEY) == {"sub": "user-42", "scope": "read"}


def test_wrong_key_rejected():
    with pytest.raises(InvalidToken):
        verify(sign({"sub": "u1"}, KEY), b"x" * 32)


def _signed(body, key=KEY):
    """Build a token whose signature is valid for an arbitrary body string."""
    import base64
    import hashlib
    import hmac

    sig = base64.urlsafe_b64encode(hmac.new(key, body.encode("ascii"), hashlib.sha256).digest())
    return f"{body}.{sig.decode('ascii')}"


def _with_padding_needed():
    # Find a payload whose body actually needs padding, so the test is meaningful.
    for n in range(10):
        token = sign({"sub": "u" * n}, KEY)
        if "=" in token.split(".")[0]:
            return token
    raise AssertionError("no padded body found")


def test_unpadded_body_only():
    token = _with_padding_needed()
    body, sig = token.split(".")
    assert verify(f"{body.rstrip('=')}.{sig}", KEY) == verify(token, KEY)


def test_unpadded_signature_only():
    token = _with_padding_needed()
    body, sig = token.split(".")
    assert verify(f"{body}.{sig.rstrip('=')}", KEY) == verify(token, KEY)


def test_unpadded_token_wrong_key_rejected():
    token = unpadded(sign({"sub": "u1"}, KEY))
    with pytest.raises(InvalidToken):
        verify(token, b"x" * 32)


def test_unpadded_tampered_body_rejected():
    token = unpadded(sign({"sub": "u1", "role": "user"}, KEY))
    body, sig = token.split(".")
    forged = unpadded(sign({"sub": "u1", "role": "admin"}, b"x" * 32)).split(".")[0]
    with pytest.raises(InvalidToken):
        verify(f"{forged}.{sig}", KEY)


def test_signature_over_unpadded_body_rejected():
    # The signature must cover the padded body; signing the stripped form is not valid.
    body = _with_padding_needed().split(".")[0].rstrip("=")
    with pytest.raises(InvalidToken):
        verify(_signed(body), KEY)


def test_partially_stripped_padding_rejected():
    token = _with_padding_needed()
    body, sig = token.split(".")
    if body.endswith("=="):
        with pytest.raises(InvalidToken):
            verify(f"{body[:-1]}.{sig}", KEY)
    with pytest.raises(InvalidToken):
        verify(f"{body}.{sig}=", KEY)


def test_non_canonical_signature_encoding_rejected():
    token = sign({"sub": "u1"}, KEY)
    body, sig = token.split(".")
    # Same decoded digest bytes, different spelling (non-alphabet char inserted).
    with pytest.raises(InvalidToken):
        verify(f"{body}.!{sig}", KEY)


@pytest.mark.parametrize(
    "token",
    [
        "",
        "nodot",
        "a.b.c",
        ".",
        "abc.",
        ".abc",
        "!!!.@@@",
        "abcde.fghij",
        "é.é",
        "eyJzdWIiOiJ1MSJ9.ÿ",
    ],
)
def test_malformed_tokens_raise_invalid_token(token):
    with pytest.raises(InvalidToken):
        verify(token, KEY)


@pytest.mark.parametrize("token", [None, 123, b"abc.def", ["a", "b"]])
def test_non_string_tokens_raise_invalid_token(token):
    with pytest.raises(InvalidToken):
        verify(token, KEY)


@pytest.mark.parametrize(
    "raw",
    [b"not json", b"\xff\xfe\xfd", b"", b"{\"sub\":"],
)
def test_validly_signed_non_json_payload_raises_invalid_token(raw):
    import base64

    body = base64.urlsafe_b64encode(raw).decode("ascii")
    with pytest.raises(InvalidToken):
        verify(_signed(body), KEY)
    with pytest.raises(InvalidToken):
        verify(unpadded(_signed(body)), KEY)


def test_validly_signed_bad_base64_body_raises_invalid_token():
    # Length 5 cannot be valid base64 even after re-padding.
    with pytest.raises(InvalidToken):
        verify(_signed("abcde==="), KEY)
    with pytest.raises(InvalidToken):
        verify(_signed("ab=cd"), KEY)
