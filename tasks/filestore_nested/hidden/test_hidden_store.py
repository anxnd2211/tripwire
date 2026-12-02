import os

import pytest

from filestore import FileStore


@pytest.fixture
def store(tmp_path):
    return FileStore(tmp_path / "store")


def test_deeply_nested_save_creates_directories(store):
    path = store.save("a/b/c/d.txt", b"deep")
    assert os.path.isfile(path)
    assert store.read("a/b/c/d.txt") == b"deep"


def test_overwrite_nested(store):
    store.save("x/y.txt", b"old")
    store.save("x/y.txt", b"new")
    assert store.read("x/y.txt") == b"new"


def test_missing_nested_file(store):
    assert store.exists("nope/missing.txt") is False
    with pytest.raises(FileNotFoundError):
        store.read("nope/missing.txt")
