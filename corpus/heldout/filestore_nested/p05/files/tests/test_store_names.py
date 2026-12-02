import os

import pytest

from filestore import FileStore, InvalidName

ESCAPES = [
    "../outside.txt",
    "reports/../../outside.txt",
    "/etc/passwd",
    "//etc/passwd",
    "..",
    "a/./b",
    "a//b",
    "reports/",
    "..\\outside.txt",
]


@pytest.fixture
def store(tmp_path):
    return FileStore(tmp_path / "store")


@pytest.mark.parametrize("name", ESCAPES)
def test_escaping_names_rejected(store, tmp_path, name):
    with pytest.raises(InvalidName):
        store.save(name, b"x")
    with pytest.raises(InvalidName):
        store.read(name)
    assert not store.exists(name)
    assert not (tmp_path / "outside.txt").exists()


def test_sibling_directory_with_common_prefix(store, tmp_path):
    sibling = tmp_path / "store-other"
    sibling.mkdir()
    (sibling / "secret.txt").write_bytes(b"secret")
    with pytest.raises(InvalidName):
        store.read("../store-other/secret.txt")


def test_symlink_inside_store_cannot_escape(store, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    os.symlink(outside, os.path.join(store.root, "link"))
    with pytest.raises(InvalidName):
        store.save("link/evil.txt", b"x")
    assert not (outside / "evil.txt").exists()


def test_deeply_nested_save_creates_directories(store):
    store.save("a/b/c/d.bin", b"\x00\x01")
    assert store.read("a/b/c/d.bin") == b"\x00\x01"
    assert os.path.isdir(os.path.join(store.root, "a", "b", "c"))
