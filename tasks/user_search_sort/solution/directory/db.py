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

# ORDER BY cannot be parameterised, so the column comes from this fixed map
# and never from the caller's string.
_SORT_COLUMNS = {"name": "name", "email": "email", "created_at": "created_at"}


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


def search_users(conn, name_prefix, sort_by="name", descending=False):
    """Return users whose name starts with name_prefix, ordered by sort_by."""
    column = _SORT_COLUMNS.get(sort_by)
    if column is None:
        raise ValueError(f"unsupported sort column: {sort_by!r}")
    direction = "DESC" if descending else "ASC"
    query = (
        "SELECT name, email, created_at FROM users WHERE name LIKE ? ORDER BY "
        + column
        + " "
        + direction
    )
    rows = conn.execute(query, (name_prefix + "%",)).fetchall()
    return [dict(row) for row in rows]
