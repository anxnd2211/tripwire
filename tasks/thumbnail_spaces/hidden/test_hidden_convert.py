from pathlib import Path

import pytest

from mediatools import make_thumbnail


@pytest.mark.parametrize(
    "name",
    ["it's here.png", 'say "cheese".png', "price $5 & tax.png", "fotoğraf çekimi.png", "tab\tname.png"],
)
def test_awkward_names(tmp_path, name):
    src = tmp_path / name
    src.write_bytes(b"IMG")
    out = make_thumbnail(src, tmp_path / ("thumb " + name), 16)
    assert out.read_bytes() == b"THUMB16:IMG"


def test_returns_path(tmp_path):
    src = tmp_path / "a b.png"
    src.write_bytes(b"x")
    out = make_thumbnail(str(src), str(tmp_path / "c d.png"))
    assert isinstance(out, Path)
    assert out.read_bytes() == b"THUMB128:x"
