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
    ["id", "NAME", "name ", "name DESC", "name; DROP TABLE users", "name, (SELECT 1)", "", None, 1],
)
def test_unsupported_sort_by_raises(conn, sort_by):
    with pytest.raises(ValueError):
        search_users(conn, "", sort_by=sort_by)
    assert len(search_users(conn, "")) == 3
