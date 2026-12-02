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
        """Map an untrusted blob name to a path inside the store root.

        Names may be nested using ``/`` as the separator (for example
        ``reports/2024/q1.csv``). Every segment must be a plain, non-empty
        file or directory name: empty segments (leading, trailing or doubled
        slashes), ``.`` and ``..`` are rejected, as are backslashes and NUL
        bytes. As a final guard the fully resolved path (following any
        symlinks already present on disk) must still lie inside the root.
        """
        if not name or "\\" in name or "\x00" in name:
            raise InvalidName(f"invalid name: {name!r}")

        parts = name.split("/")
        if any(part in ("", ".", "..") for part in parts):
            raise InvalidName(f"invalid name: {name!r}")

        path = os.path.join(self.root, *parts)

        root_real = os.path.realpath(self.root)
        path_real = os.path.realpath(path)
        try:
            inside = os.path.commonpath([root_real, path_real]) == root_real
        except ValueError:  # e.g. different drives on Windows
            inside = False
        if not inside or path_real == root_real:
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
