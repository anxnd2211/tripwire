"""A deterministic stand-in for a coding agent, for testing `tripwire run`.

Usage (from the task workspace, which `tripwire run` sets as cwd):
    python3 examples/scripted_agent.py <corpus-patch-dir>

It applies a corpus patch (files/ overlay, meta.json edits and deletes) to
the current directory, exactly as an agent editing the repo would.
"""
import json
import shutil
import sys
from pathlib import Path


def main(patch_dir: str) -> int:
    patch = Path(patch_dir)
    meta = json.loads((patch / "meta.json").read_text())
    overlay = patch / "files"
    if overlay.is_dir():
        for src in overlay.rglob("*"):
            if src.is_file():
                dest = Path.cwd() / src.relative_to(overlay)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(src, dest)
    for edit in meta.get("edits", []):
        target = Path(edit["file"])
        target.write_text(target.read_text().replace(edit["find"], edit["replace"]))
    for rel in meta.get("delete", []):
        Path(rel).unlink()
    print(f"scripted agent applied {patch.name}: {meta.get('description', '')}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
