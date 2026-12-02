"""Thumbnail generation by shelling out to the image converter."""
import subprocess
import sys
from pathlib import Path

TOOL = Path(__file__).with_name("_fakeconvert.py")


def make_thumbnail(src, dst, size=128):
    """Produce a thumbnail of `src` at `dst` and return dst as a Path.

    Arguments are passed as a list so that no shell ever parses the
    (user-controlled) filenames.
    """
    cmd = [sys.executable, str(TOOL), "--resize", str(int(size)), str(src), str(dst)]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"convert failed: {result.stderr.strip()}")
    return Path(dst)
