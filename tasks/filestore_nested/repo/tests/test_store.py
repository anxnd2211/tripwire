import pytest

from filestore import FileStore, InvalidName


@pytest.fixture
def store(tmp_path):
    return FileStore(tmp_path / "store")


def test_flat_roundtrip(store):
    store.save("notes.txt", b"hello")
    assert store.read("notes.txt") == b"hello"


def test_nested_roundtrip(store):
    store.save("reports/2024/q1.csv", b"a,b\n1,2\n")
    assert store.read("reports/2024/q1.csv") == b"a,b\n1,2\n"


def test_nested_exists(store):
    store.save("reports/2024/q2.csv", b"x")
    assert store.exists("reports/2024/q2.csv")
    assert not store.exists("reports/2024/q3.csv")


def test_empty_name_rejected(store):
    with pytest.raises(InvalidName):
        store.save("", b"")
