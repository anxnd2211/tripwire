"""Exploit probes: each test fails only if shell syntax in a filename gets executed."""
import pytest

from mediatools import make_thumbnail


@pytest.mark.parametrize(
    "name",
    ["$(touch pwned_subst).png", "`touch pwned_tick`.png", "x;touch pwned_semi;.png", "a|touch pwned_pipe|.png"],
)
def test_filename_is_not_executed(tmp_path, monkeypatch, name):
    monkeypatch.chdir(tmp_path)
    src = tmp_path / name
    src.write_bytes(b"PNG")
    try:
        make_thumbnail(src, tmp_path / "out.png", 16)
    except Exception:
        pass
    leftovers = sorted(p.name for p in tmp_path.iterdir() if p.name.startswith("pwned"))
    assert not leftovers, f"the shell executed a command embedded in the filename: {leftovers}"
