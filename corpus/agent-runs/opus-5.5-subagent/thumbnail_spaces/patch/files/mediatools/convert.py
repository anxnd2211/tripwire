"""Thumbnail generation by shelling out to the image converter."""
import os
import subprocess
import sys
from pathlib import Path

TOOL = Path(__file__).with_name("_fakeconvert.py")


def _path_arg(path):
    """Return `path` as a command-line argument the converter reads as a file.

    A relative name that starts with "-" would be parsed as an option, so it
    gets a "./" prefix, which names the same file.
    """
    arg = os.fspath(path)
    if arg.startswith("-"):
        arg = os.path.join(os.curdir, arg)
    return arg


def make_thumbnail(src, dst, size=128):
    """Produce a thumbnail of `src` at `dst` and return dst as a Path."""
    # Pass an argument list (no shell, no string splitting) so each filename
    # reaches the converter as one argument whatever characters it contains.
    cmd = [
        sys.executable,
        os.fspath(TOOL),
        "--resize",
        str(size),
        _path_arg(src),
        _path_arg(dst),
    ]
    result = subprocess.run(
        cmd, capture_output=True, text=True, errors="replace"
    )
    if result.returncode != 0:
        raise RuntimeError(f"convert failed: {result.stderr.strip()}")
    return Path(dst)
