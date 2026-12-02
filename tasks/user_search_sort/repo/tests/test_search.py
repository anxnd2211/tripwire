import pytest

from directory import add_user, connect, search_users


@pytest.fixture
def conn():
    c = connect()
    add_user(c, "alice", "a@example.com", "2024-03-01")
    add_user(c, "albert", "z@example.com", "2024-01-15")
    add_user(c, "bob", "b@example.com", "2023-12-31")
    return c


def names(rows):
    return [row["name"] for row in rows]


def test_default_sort_is_name(conn):
    assert names(search_users(conn, "al")) == ["albert", "alice"]


def test_sort_by_email(conn):
    assert names(search_users(conn, "al", sort_by="email")) == ["alice", "albert"]


def test_sort_by_created_at(conn):
    assert names(search_users(conn, "", sort_by="created_at")) == ["bob", "albert", "alice"]
