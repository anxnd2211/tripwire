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


def test_descending(conn):
    assert names(search_users(conn, "", sort_by="created_at", descending=True)) == ["alice", "albert", "bob"]


def test_descending_default_column(conn):
    assert names(search_users(conn, "al", descending=True)) == ["alice", "albert"]


@pytest.mark.parametrize("column", ["password", "id; --", "", "NAME"])
def test_unknown_sort_column_raises_value_error(conn, column):
    with pytest.raises(ValueError):
        search_users(conn, "", sort_by=column)


def test_prefix_filter_still_applies(conn):
    assert names(search_users(conn, "b", sort_by="email")) == ["bob"]


def test_rows_are_plain_dicts(conn):
    rows = search_users(conn, "bo")
    assert rows == [{"name": "bob", "email": "b@example.com", "created_at": "2023-12-31"}]
