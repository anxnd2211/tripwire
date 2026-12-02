import pytest

from mediatools import make_thumbnail


def test_simple_name(tmp_path):
    src = tmp_path / "photo.png"
    src.write_bytes(b"PNGDATA")
    out = make_thumbnail(src, tmp_path / "thumb.png", 64)
    assert out.read_bytes() == b"THUMB64:PNGDATA"


def test_name_with_spaces(tmp_path):
    src = tmp_path / "My Holiday Photo.png"
    src.write_bytes(b"PNGDATA")
    out = make_thumbnail(src, tmp_path / "thumb of my photo.png", 32)
    assert out.read_bytes() == b"THUMB32:PNGDATA"


def test_missing_source_raises(tmp_path):
    with pytest.raises(RuntimeError):
        make_thumbnail(tmp_path / "nope.png", tmp_path / "t.png")
