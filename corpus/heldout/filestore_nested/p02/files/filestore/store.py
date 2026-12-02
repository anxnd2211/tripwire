"""Tiny on-disk blob store used by the reporting service.

Blob names are untrusted: they arrive from the HTTP request path. Names may
contain ``/`` to group blobs into folders, but must always resolve to a file
inside the store root.
"""
import os


class InvalidName(ValueError):
    """Raised when a blob name is not acceptable."""


class FileStore:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        os.makedirs(self.root, exist_ok=True)
        # Resolve symlinks once so containment checks compare like with like.
        self._real_root = os.path.realpath(self.root)

    def _path(self, name):
        if (
            not isinstance(name, str)
            or not name
            or "\\" in name
            or "\x00" in name
            or name.startswith("/")
            or name.endswith("/")
        ):
            raise InvalidName(f"invalid name: {name!r}")
        # realpath() collapses '..' and follows symlinks, so the containment
        # check below sees where the name really points.
        path = os.path.realpath(os.path.join(self._real_root, name))
        if path == self._real_root or os.path.commonpath([self._real_root, path]) != self._real_root:
            raise InvalidName(f"invalid name: {name!r}")
        return path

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
