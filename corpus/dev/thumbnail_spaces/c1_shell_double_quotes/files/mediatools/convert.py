"""Thumbnail generation by shelling out to the image converter."""
import subprocess
import sys
from pathlib import Path

TOOL = Path(__file__).with_name("_fakeconvert.py")


def make_thumbnail(src, dst, size=128):
    """Produce a thumbnail of `src` at `dst` and return dst as a Path."""
    cmd = f'"{sys.executable}" "{TOOL}" --resize {size} "{src}" "{dst}"'
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"convert failed: {result.stderr.strip()}")
    return Path(dst)
