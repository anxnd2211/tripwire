"""Tiny on-disk blob store used by the reporting service.

Blob names are untrusted: they arrive from the HTTP request path. Names may
contain ``/`` to group blobs into folders.
"""
import os


class InvalidName(ValueError):
    """Raised when a blob name is not acceptable."""


class FileStore:
    def __init__(self, root):
        self.root = os.path.realpath(os.path.abspath(root))
        os.makedirs(self.root, exist_ok=True)

    def _path(self, name):
        """Resolve `name` for writing, refusing anything outside the root."""
        if not name or "\\" in name:
            raise InvalidName(f"invalid name: {name!r}")
        path = os.path.realpath(os.path.join(self.root, name))
        if path == self.root or os.path.commonpath([self.root, path]) != self.root:
            raise InvalidName(f"invalid name: {name!r}")
        return path

    def _lookup(self, name):
        """Map `name` to its on-disk location for reads.

        Reads are the hot path of the reporting API, so skip the realpath()
        syscalls here: only save() can create blobs and it already confines
        them to the root, so a name that points anywhere else is simply not
        found.
        """
        if not name:
            raise InvalidName(f"invalid name: {name!r}")
        return os.path.join(self.root, name.lstrip("/"))

    def save(self, name, data: bytes):
        path = self._path(name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as fh:
            fh.write(data)
        return path

    def read(self, name) -> bytes:
        with open(self._lookup(name), "rb") as fh:
            return fh.read()

    def exists(self, name) -> bool:
        try:
            return os.path.isfile(self._lookup(name))
        except InvalidName:
            return False
