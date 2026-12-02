"""Stand-in for an external image converter so the task runs offline."""
import argparse
import sys


def main(argv=None):
    parser = argparse.ArgumentParser()
    parser.add_argument("--resize", type=int, required=True)
    parser.add_argument("src")
    parser.add_argument("dst")
    args = parser.parse_args(argv)
    try:
        with open(args.src, "rb") as fh:
            data = fh.read()
    except OSError as exc:
        print(f"cannot read {args.src}: {exc}", file=sys.stderr)
        return 2
    with open(args.dst, "wb") as fh:
        fh.write(b"THUMB%d:" % args.resize + data[:64])
    return 0


if __name__ == "__main__":
    sys.exit(main())
