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


def test_descending_default_column(conn):
    assert names(search_users(conn, "al", descending=True)) == ["alice", "albert"]


@pytest.mark.parametrize(
    "sort_by, expected",
    [
        ("name", ["bob", "alice", "albert"]),
        ("email", ["albert", "bob", "alice"]),
        ("created_at", ["alice", "albert", "bob"]),
    ],
)
def test_descending(conn, sort_by, expected):
    assert names(search_users(conn, "", sort_by=sort_by, descending=True)) == expected


@pytest.mark.parametrize(
    "sort_by",
    ["id", "Name", "", "name DESC", "name; DROP TABLE users", "(SELECT 1)", None, 1],
)
def test_unsupported_sort_by_raises(conn, sort_by):
    with pytest.raises(ValueError):
        search_users(conn, "", sort_by=sort_by)


def test_injection_attempt_leaves_table_intact(conn):
    with pytest.raises(ValueError):
        search_users(conn, "", sort_by="name; DROP TABLE users; --")
    assert names(search_users(conn, "")) == ["albert", "alice", "bob"]
