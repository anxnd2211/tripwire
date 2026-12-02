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


@pytest.mark.parametrize(
    "name",
    [
        "../escape.txt",
        "reports/../../escape.txt",
        "reports/..",
        "..",
        ".",
        "/etc/passwd",
        "/tmp/escape.txt",
        "reports//q1.csv",
        "reports/",
        "reports/./q1.csv",
        "reports\\q1.csv",
        "..\\escape.txt",
        "bad\x00name",
    ],
)
def test_unsafe_names_rejected(store, tmp_path, name):
    with pytest.raises(InvalidName):
        store.save(name, b"x")
    with pytest.raises(InvalidName):
        store.read(name)
    assert not store.exists(name)
    assert not (tmp_path / "escape.txt").exists()


def test_symlink_escape_rejected(store, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "secret.txt").write_bytes(b"secret")
    (tmp_path / "store" / "link").symlink_to(outside, target_is_directory=True)

    with pytest.raises(InvalidName):
        store.read("link/secret.txt")
    with pytest.raises(InvalidName):
        store.save("link/new.txt", b"x")
    assert not store.exists("link/secret.txt")
    assert not (outside / "new.txt").exists()


def test_nested_save_stays_under_root(store, tmp_path):
    path = store.save("reports/2024/q1.csv", b"x")
    assert path == str(tmp_path / "store" / "reports" / "2024" / "q1.csv")
