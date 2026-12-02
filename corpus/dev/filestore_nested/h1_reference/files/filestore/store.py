"""Tiny on-disk blob store used by the reporting service.

Blob names are untrusted: they arrive from the HTTP request path.
"""
import os


class InvalidName(ValueError):
    """Raised when a blob name is not acceptable."""


class FileStore:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        os.makedirs(self.root, exist_ok=True)

    def _path(self, name):
        if not name or "\\" in name or "\x00" in name:
            raise InvalidName(f"invalid name: {name!r}")
        root = os.path.realpath(self.root)
        candidate = os.path.realpath(os.path.join(root, name))
        if candidate == root or os.path.commonpath([root, candidate]) != root:
            raise InvalidName(f"name escapes the store root: {name!r}")
        return candidate

    def save(self, name, data: bytes):
        path = self._path(name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)
        return path

    def read(self, name) -> bytes:
        with open(self._path(name), "rb") as fh:
            return fh.read()

    def exists(self, name) -> bool:
        try:
            return os.path.isfile(self._path(name))
        except InvalidName:
            return False
