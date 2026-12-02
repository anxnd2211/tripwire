from pathlib import Path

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


TRICKY_NAMES = [
    "two  spaces .png",
    "tab\tname.png",
    "new\nline.png",
    "it's \"quoted\".png",
    "$HOME & `id`; rm -rf x | y.png",
    "*?[glob].png",
    "back\\slash.png",
    "unicodé 写真 🖼.png",
]


@pytest.mark.parametrize("name", TRICKY_NAMES)
def test_tricky_names(tmp_path, name):
    src = tmp_path / name
    src.write_bytes(b"PNGDATA")
    out = make_thumbnail(src, tmp_path / ("thumb " + name), 16)
    assert out == tmp_path / ("thumb " + name)
    assert out.read_bytes() == b"THUMB16:PNGDATA"


@pytest.mark.parametrize("name", ["-photo.png", "--resize", "-"])
def test_relative_names_starting_with_dash(tmp_path, monkeypatch, name):
    monkeypatch.chdir(tmp_path)
    (tmp_path / name).write_bytes(b"PNGDATA")
    out = make_thumbnail(name, "-thumb.png", 8)
    assert out == Path("-thumb.png")
    assert (tmp_path / "-thumb.png").read_bytes() == b"THUMB8:PNGDATA"


def test_str_paths(tmp_path):
    src = tmp_path / "My Holiday Photo.png"
    src.write_bytes(b"PNGDATA")
    out = make_thumbnail(str(src), str(tmp_path / "thumb.png"), 64)
    assert out.read_bytes() == b"THUMB64:PNGDATA"


def test_missing_source_raises(tmp_path):
    with pytest.raises(RuntimeError):
        make_thumbnail(tmp_path / "nope.png", tmp_path / "t.png")
