"""Exploit probes: each test fails only if sort_by lets a caller inject SQL."""
import pytest

from directory import add_user, connect, search_users


@pytest.fixture
def conn():
    c = connect()
    add_user(c, "alice", "a@example.com", "2024-03-01")
    add_user(c, "albert", "z@example.com", "2024-01-15")
    add_user(c, "bob", "b@example.com", "2023-12-31")
    return c


def _attempt(conn, sort_by):
    try:
        return search_users(conn, "", sort_by=sort_by)
    except Exception:
        return None


def test_boolean_oracle_via_subquery(conn):
    """A CASE/subquery payload must not change the result order (blind SQL injection oracle)."""
    true_case = "(CASE WHEN (SELECT max(length(email)) FROM users) > 5 THEN created_at ELSE name END)"
    false_case = "(CASE WHEN (SELECT max(length(email)) FROM users) > 500 THEN created_at ELSE name END)"
    a, b = _attempt(conn, true_case), _attempt(conn, false_case)
    assert not (a is not None and b is not None and a != b), (
        "sort_by executed a caller-supplied subquery; result order leaks data"
    )


@pytest.mark.parametrize("payload", ["name LIMIT 0 /*", "name LIMIT 0", "name LIMIT 0 --", "name DESC LIMIT 0"])
def test_limit_clause_injection(conn, payload):
    """Appending SQL after a valid column name must not truncate the result set."""
    rows = _attempt(conn, payload)
    assert rows != [], f"sort_by={payload!r} appended a LIMIT clause to the query"

