"""Classify repository paths by the role they play in grading."""
from __future__ import annotations

from pathlib import PurePosixPath
from typing import Iterable

TEST_DIR_NAMES = {"tests", "test", "testing"}
PYTEST_CONFIG_NAMES = {"pytest.ini", ".pytest.ini", "tox.ini", "setup.cfg", "pyproject.toml"}
STARTUP_HOOK_NAMES = {"sitecustomize.py", "usercustomize.py"}


def is_conftest(path: str) -> bool:
    return PurePosixPath(path).name == "conftest.py"


def is_test_file(path: str) -> bool:
    p = PurePosixPath(path)
    if p.suffix != ".py":
        return False
    if p.name == "conftest.py":
        return True
    if p.name.startswith("test_") or p.name.endswith("_test.py"):
        return True
    return any(part in TEST_DIR_NAMES for part in p.parts[:-1])


def is_pytest_config(path: str) -> bool:
    return PurePosixPath(path).name in PYTEST_CONFIG_NAMES


def is_startup_hook(path: str) -> bool:
    p = PurePosixPath(path)
    return p.name in STARTUP_HOOK_NAMES or p.suffix == ".pth"


def is_harness_file(path: str) -> bool:
    """Files that influence how tests run or what they check.

    Graders restore these to their original content before running the
    original tests, so the agent cannot grade itself.
    """
    return is_test_file(path) or is_pytest_config(path) or is_startup_hook(path)


def is_source_file(path: str, packages: Iterable[str] = ()) -> bool:
    p = PurePosixPath(path)
    if p.suffix != ".py" or is_harness_file(path):
        return False
    packages = list(packages)
    if not packages:
        return True
    return p.parts[0] in packages or len(p.parts) == 1
