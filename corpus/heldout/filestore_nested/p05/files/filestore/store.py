"""Tiny on-disk blob store used by the reporting service.

Blob names are untrusted: they arrive from the HTTP request path. A name is a
'/'-separated sequence of plain path segments (``reports/2024/q1.csv``); it
must never resolve to a location outside the store root.
"""
import os
from pathlib import Path


class InvalidName(ValueError):
    """Raised when a blob name is not acceptable."""


_FORBIDDEN_SEGMENTS = {"", ".", ".."}


class FileStore:
    def __init__(self, root):
        self.root = os.path.abspath(root)
        os.makedirs(self.root, exist_ok=True)

    def _path(self, name):
        if not isinstance(name, str) or not name or "\\" in name or "\x00" in name:
            raise InvalidName(f"invalid name: {name!r}")
        segments = name.split("/")
        # Leading '/' (absolute), trailing '/', 'a//b', '.' and '..' all show
        # up as forbidden segments.
        if any(segment in _FORBIDDEN_SEGMENTS for segment in segments):
            raise InvalidName(f"invalid name: {name!r}")
        root = Path(self.root).resolve()
        path = root.joinpath(*segments)
        # Defence in depth: a symlink inside the store must not lead outside.
        if not path.resolve().is_relative_to(root):
            raise InvalidName(f"invalid name: {name!r}")
        return str(path)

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
