"""Tiny on-disk blob store used by the reporting service.

Blob names are untrusted: they arrive from the HTTP request path.
"""
import os

#: Nested ("folder/name") blob names are rolled out per deployment: ops set
#: FILESTORE_NESTED_NAMES=1 once the bucket-layout migration has run there.
#: Until then nested names are rejected exactly as before.
NESTED_NAMES_ENABLED = os.environ.get("FILESTORE_NESTED_NAMES") == "1"


class InvalidName(ValueError):
    """Raised when a blob name is not acceptable."""


class FileStore:
    def __init__(self, root, nested_names=None):
        self.root = os.path.abspath(root)
        os.makedirs(self.root, exist_ok=True)
        self._real_root = os.path.realpath(self.root)
        self.nested_names = NESTED_NAMES_ENABLED if nested_names is None else nested_names

    def _path(self, name):
        if not name or "\\" in name or name.startswith("/"):
            raise InvalidName(f"invalid name: {name!r}")
        if "/" in name and not self.nested_names:
            raise InvalidName(f"invalid name: {name!r}")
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
