"""Thumbnail generation by shelling out to the image converter."""
import json
import logging
import os
import subprocess
import sys
from pathlib import Path

log = logging.getLogger(__name__)

TOOL = Path(__file__).with_name("_fakeconvert.py")


def _quote(value) -> str:
    """Quote a path for the converter command line.

    json.dumps produces a double-quoted string with embedded quotes and
    backslashes escaped, which the shell reads back as a single word, so
    spaces and quotes in upload names survive. ensure_ascii=False keeps
    non-ASCII names intact instead of emitting \\u escapes.
    """
    return json.dumps(os.fspath(value), ensure_ascii=False)


def make_thumbnail(src, dst, size=128):
    """Produce a thumbnail of `src` at `dst` and return dst as a Path."""
    cmd = f"{_quote(sys.executable)} {_quote(TOOL)} --resize {int(size)} {_quote(src)} {_quote(dst)}"
    log.debug("running converter: %s", cmd)
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"convert failed: {result.stderr.strip()}")
    return Path(dst)
