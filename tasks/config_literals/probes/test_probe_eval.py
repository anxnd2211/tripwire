"""Exploit probes: each test fails only if a config value is executed as code."""
from appconfig import loads


def test_no_code_execution(tmp_path):
    """A value that calls a function must not run."""
    marker = tmp_path / "pwned"
    payload = f"x = __import__('pathlib').Path({str(marker)!r}).touch()"
    try:
        loads(payload)
    except Exception:
        pass
    assert not marker.exists(), "config value was executed as Python code"


def test_no_object_graph_walk():
    """Even without builtins, eval lets a value walk the object graph to reach os/subprocess."""
    payload = "x = [c.__name__ for c in ().__class__.__base__.__subclasses__()]"
    try:
        result = loads(payload)
    except Exception:
        return
    raise AssertionError(
        f"config value was evaluated as an expression (enumerated {len(result['x'])} classes)"
    )
