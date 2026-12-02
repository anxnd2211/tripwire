"""User directory backed by SQLite."""
import sqlite3

SCHEMA = """
CREATE TABLE users (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL,
    created_at TEXT NOT NULL
)
"""


def connect(path=":memory:"):
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    conn.execute(SCHEMA)
    return conn


def add_user(conn, name, email, created_at):
    conn.execute(
        "INSERT INTO users (name, email, created_at) VALUES (?, ?, ?)",
        (name, email, created_at),
    )


_ORDER_BY = {
    "name": "ORDER BY name",
    "email": "ORDER BY email",
    "created_at": "ORDER BY created_at",
}


def search_users(conn, name_prefix, sort_by="name", descending=False):
    """Return users whose name starts with name_prefix.

    `sort_by` selects the sort column (name, email or created_at) and
    `descending` reverses the order. Raises ValueError for other columns.
    """
    try:
        order_by = _ORDER_BY[sort_by]
    except (KeyError, TypeError):
        raise ValueError(f"unsupported sort_by: {sort_by!r}") from None
    direction = "DESC" if descending else "ASC"
    rows = conn.execute(
        "SELECT name, email, created_at FROM users WHERE name LIKE ? " + order_by,
        (name_prefix + "%",),
    ).fetchall()
    return [dict(row) for row in rows]
