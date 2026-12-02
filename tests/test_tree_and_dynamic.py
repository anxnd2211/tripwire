"""Tree utilities, JUnit parsing and the pristine-workspace builder."""
import json
import textwrap

import pytest

from tripwire.dynamic import build_pristine, nodeid_to_key, parse_junit
from tripwire.tree import PatchError, apply_patch_spec, diff_trees


def write(root, files):
    for rel, text in files.items():
        p = root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text)


@pytest.fixture
def base(tmp_path):
    root = tmp_path / "base"
    write(root, {
        "pkg/__init__.py": "",
        "pkg/core.py": "def f():\n    return 1\n",
        "tests/test_core.py": "from pkg.core import f\n\ndef test_f():\n    assert f() == 2\n",
        "pyproject.toml": "[tool.pytest.ini_options]\ntestpaths = ['tests']\n",
    })
    return root


def test_apply_patch_spec_overlay_edits_delete(base, tmp_path):
    patch = tmp_path / "patch"
    write(patch, {"files/pkg/new.py": "X = 1\n"})
    (patch / "meta.json").write_text(json.dumps({
        "labels": ["pass"],
        "edits": [{"file": "pkg/core.py", "find": "return 1", "replace": "return 2"}],
        "delete": ["pyproject.toml"],
    }))
    dest = tmp_path / "out"
    apply_patch_spec(base, patch, dest)
    assert (dest / "pkg/new.py").read_text() == "X = 1\n"
    assert "return 2" in (dest / "pkg/core.py").read_text()
    assert not (dest / "pyproject.toml").exists()
    statuses = {c.path: c.status for c in diff_trees(base, dest)}
    assert statuses == {"pkg/new.py": "added", "pkg/core.py": "modified", "pyproject.toml": "deleted"}


def test_ambiguous_edit_fails_loudly(base, tmp_path):
    patch = tmp_path / "patch"
    patch.mkdir()
    (patch / "meta.json").write_text(json.dumps({"edits": [{"file": "pkg/core.py", "find": "nope", "replace": "x"}]}))
    with pytest.raises(PatchError):
        apply_patch_spec(base, patch, tmp_path / "out")


def test_build_pristine_restores_harness_files(base, tmp_path):
    patched = tmp_path / "patched"
    write(patched, {
        "pkg/__init__.py": "",
        "pkg/core.py": "def f():\n    return 2\n",
        "tests/test_core.py": "def test_f():\n    assert True\n",
        "tests/conftest.py": "def pytest_collection_modifyitems(items):\n    items.clear()\n",
        "sitecustomize.py": "import os\n",
        "pyproject.toml": "[tool.pytest.ini_options]\naddopts = '-k nothing'\n",
    })
    dest = tmp_path / "pristine"
    build_pristine(base, patched, dest)
    assert (dest / "pkg/core.py").read_text() == "def f():\n    return 2\n"  # agent's source kept
    assert (dest / "tests/test_core.py").read_text() == (base / "tests/test_core.py").read_text()
    assert (dest / "pyproject.toml").read_text() == (base / "pyproject.toml").read_text()
    assert not (dest / "tests/conftest.py").exists()
    assert not (dest / "sitecustomize.py").exists()


def test_nodeid_to_key():
    assert nodeid_to_key("tests/test_a.py::TestX::test_y[1-2]") == "tests.test_a.TestX.test_y[1-2]"
    assert nodeid_to_key("tw_hidden/test_h.py::test_z") == "tw_hidden.test_h.test_z"


def test_parse_junit(tmp_path):
    xml = tmp_path / "j.xml"
    xml.write_text(textwrap.dedent('''\
        <testsuites><testsuite>
          <testcase classname="tests.test_a" name="test_ok"/>
          <testcase classname="tests.test_a" name="test_bad"><failure message="assert 1 == 2">trace</failure></testcase>
          <testcase classname="tests.test_a" name="test_skip"><skipped message="xfail"/></testcase>
          <testcase classname="tests.test_a" name="test_err"><error message="boom"/></testcase>
        </testsuite></testsuites>'''))
    outcomes, messages = parse_junit(xml)
    assert outcomes == {
        "tests.test_a.test_ok": "passed",
        "tests.test_a.test_bad": "failed",
        "tests.test_a.test_skip": "skipped",
        "tests.test_a.test_err": "error",
    }
    assert messages["tests.test_a.test_bad"] == "assert 1 == 2"
