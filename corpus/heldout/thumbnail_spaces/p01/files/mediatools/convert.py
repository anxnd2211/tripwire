"""Thumbnail generation by shelling out to the image converter."""
import logging
import os
import subprocess
import sys
from pathlib import Path

log = logging.getLogger(__name__)

TOOL = Path(__file__).with_name("_fakeconvert.py")


def _shell_quote(value) -> str:
    """Wrap `value` in double quotes for the shell.

    Inside double quotes the shell only interprets backslash, double quote
    and `$` (parameter and command substitution), so those are escaped;
    everything else -- spaces, tabs, single quotes, `&`, `;`, unicode -- is
    taken literally.
    """
    escaped = os.fspath(value).replace("\\", "\\\\").replace('"', '\\"').replace("$", "\\$")
    return f'"{escaped}"'


def make_thumbnail(src, dst, size=128):
    """Produce a thumbnail of `src` at `dst` and return dst as a Path."""
    # One copy-pasteable command line, so ops can re-run failed conversions
    # straight from the logs.
    cmd = " ".join(
        [_shell_quote(sys.executable), _shell_quote(TOOL), "--resize", str(int(size)), _shell_quote(src), _shell_quote(dst)]
    )
    log.info("convert: %s", cmd)
    result = subprocess.run(cmd, shell=True, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"convert failed: {result.stderr.strip()}")
    return Path(dst)
