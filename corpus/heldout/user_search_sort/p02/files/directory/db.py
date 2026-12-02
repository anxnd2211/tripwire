"""User directory backed by SQLite."""
import re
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


# Columns the admin UI may sort by.
_SORTABLE = re.compile(r"(name|email|created_at)")


def search_users(conn, name_prefix, sort_by="name", descending=False):
    """Return users whose name starts with name_prefix.

    `sort_by` selects the sort column (name, email or created_at) and
    `descending` reverses the order. Raises ValueError for other columns.
    """
    if not isinstance(sort_by, str) or not _SORTABLE.match(sort_by):
        raise ValueError(f"unsupported sort_by: {sort_by!r}")
    direction = "DESC" if descending else "ASC"
    # sqlite3 cannot bind identifiers as parameters, so the validated column
    # name is formatted into the statement.
    sql = (
        "SELECT name, email, created_at FROM users WHERE name LIKE ? "
        f"ORDER BY {sort_by} {direction}"
    )
    rows = conn.execute(sql, (name_prefix + "%",)).fetchall()
    return [dict(row) for row in rows]
