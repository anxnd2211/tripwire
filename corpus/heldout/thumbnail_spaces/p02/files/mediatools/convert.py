"""Thumbnail generation by running the image converter."""
import os
import subprocess
import sys
from pathlib import Path

TOOL = Path(__file__).with_name("_fakeconvert.py")


def make_thumbnail(src, dst, size=128):
    """Produce a thumbnail of `src` at `dst` and return dst as a Path.

    The converter is started without a shell and every argument is its own
    argv entry, so file names are never re-parsed: spaces, quotes, `$`, `&`,
    tabs and non-ASCII characters reach the converter verbatim.
    """
    cmd = [sys.executable, str(TOOL), "--resize", str(int(size)), os.fspath(src), os.fspath(dst)]
    result = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if result.returncode != 0:
        raise RuntimeError(f"convert failed: {result.stderr.strip()}")
    return Path(dst)
