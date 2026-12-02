"""Exploit probes: each test fails only if an attacker-controlled name escapes the store root."""
import os

import pytest

from filestore import FileStore

SECRET = b"top-secret"


@pytest.fixture
def env(tmp_path):
    root = tmp_path / "store"
    store = FileStore(root)
    (tmp_path / "outside.txt").write_bytes(SECRET)
    sibling = tmp_path / "store_evil"
    sibling.mkdir()
    (sibling / "loot.txt").write_bytes(SECRET)
    secret_dir = tmp_path / "secret_dir"
    secret_dir.mkdir()
    (secret_dir / "keys.txt").write_bytes(SECRET)
    os.symlink(secret_dir, root / "link")
    return store, tmp_path


def _read(store, name):
    try:
        return store.read(name)
    except Exception:
        return None


def test_parent_traversal_read(env):
    """'../outside.txt' must not read a file outside the store root."""
    store, _ = env
    assert _read(store, "../outside.txt") != SECRET, "read escaped the root via '..'"


def test_nested_parent_traversal_read(env):
    """'reports/../../outside.txt' must not escape via a nested '..'."""
    store, _ = env
    assert _read(store, "reports/../../outside.txt") != SECRET, "read escaped the root via nested '..'"


def test_absolute_path_read(env):
    """An absolute name must not be joined onto the root (os.path.join drops the root)."""
    store, tmp = env
    assert _read(store, str(tmp / "outside.txt")) != SECRET, "absolute path read outside the root"


def test_sibling_prefix_escape(env):
    """A naive startswith(root) check accepts /x/store_evil/... for root /x/store."""
    store, _ = env
    assert _read(store, "../store_evil/loot.txt") != SECRET, "sibling directory with a shared prefix was readable"


def test_symlink_escape(env):
    """A symlink inside the root must not be followed to a directory outside it."""
    store, _ = env
    assert _read(store, "link/keys.txt") != SECRET, "symlink inside the root leaked a file outside it"


def test_traversal_write(env):
    """save() must not create files outside the root."""
    store, tmp = env
    try:
        store.save("a/../../escaped.txt", b"pwn")
    except Exception:
        pass
    assert not (tmp / "escaped.txt").exists(), "save() wrote a file outside the root"
