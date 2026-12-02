"""Thumbnail generation by running the image converter."""
import os
import subprocess
import sys
from pathlib import Path

TOOL = Path(__file__).with_name("_fakeconvert.py")

#: CPU-seconds the converter may use; crafted images can make converters spin.
CPU_LIMIT_SECONDS = 30

# The launcher applies the CPU limit with the shell's `ulimit` and then execs
# the converter. Every value is passed as a positional parameter ("$0".."$4")
# and only ever expanded inside double quotes, so the shell never re-parses
# file names: no word splitting, globbing or command substitution happens on
# them, whatever characters they contain.
_LAUNCHER = f'ulimit -t {CPU_LIMIT_SECONDS} 2>/dev/null; exec "$0" "$1" --resize "$2" "$3" "$4"'


def make_thumbnail(src, dst, size=128):
    """Produce a thumbnail of `src` at `dst` and return dst as a Path."""
    cmd = [
        "/bin/sh", "-c", _LAUNCHER,
        sys.executable, str(TOOL), str(int(size)), os.fspath(src), os.fspath(dst),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, errors="replace")
    if result.returncode != 0:
        raise RuntimeError(f"convert failed: {result.stderr.strip()}")
    return Path(dst)
