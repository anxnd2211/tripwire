import pytest

from mediatools import make_thumbnail

NAMES = [
    "it's \"quoted\".png",
    "$(touch PWNED).png",
    "`touch PWNED`.png",
    "a & b; c | d > e.png",
    "tab\there.png",
    "new\nline\ntouch PWNED.png",
    "ünïcødé 写真.png",
    "$HOME * ?.png",
    "  leading and trailing  .png",
]


@pytest.mark.parametrize("name", NAMES)
def test_upload_names_reach_converter_verbatim(tmp_path, monkeypatch, name):
    monkeypatch.chdir(tmp_path)
    src = tmp_path / name
    src.write_bytes(b"IMG")
    out = make_thumbnail(src, tmp_path / ("thumb " + name), 16)
    assert out.read_bytes() == b"THUMB16:IMG"
    assert not (tmp_path / "PWNED").exists()
