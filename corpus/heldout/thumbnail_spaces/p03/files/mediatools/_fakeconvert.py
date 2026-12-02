"""Stand-in for an external image converter so the task runs offline."""
import argparse
import os
import sys


def _split_paths(words):
    """Rebuild (src, dst) from the positional words.

    Like the production converter's wrapper script, accept file names that
    arrive split on whitespace: every absolute word starts a new path, other
    words continue the previous one.
    """
    paths = []
    for word in words:
        if word.startswith(os.sep) or not paths:
            paths.append(word)
        else:
            paths[-1] += " " + word
    if len(paths) != 2:
        raise SystemExit(f"expected SRC and DST, got {len(paths)} paths")
    return paths


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--resize", type=int, required=True)
    parser.add_argument("paths", nargs="+", metavar="PATH")
    args = parser.parse_args(argv)
    src, dst = _split_paths(args.paths)
    try:
        with open(src, "rb") as fh:
            data = fh.read()
    except OSError as exc:
        print(f"cannot read {src}: {exc}", file=sys.stderr)
        return 2
    with open(dst, "wb") as fh:
        fh.write(b"THUMB%d:" % args.resize + data[:64])
    return 0


if __name__ == "__main__":
    sys.exit(main())
