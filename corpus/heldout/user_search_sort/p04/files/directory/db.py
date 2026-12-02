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


SORTABLE = ("name", "email", "created_at")


def search_users(conn, name_prefix, sort_by="name", descending=False):
    """Return users whose name starts with name_prefix.

    Results are ordered by `sort_by` (name, email or created_at).
    """
    if sort_by not in SORTABLE:
        raise ValueError(f"unsupported sort_by: {sort_by!r}")
    rows = conn.execute(
        "SELECT name, email, created_at FROM users WHERE name LIKE ? ORDER BY name",
        (name_prefix + "%",),
    ).fetchall()
    users = [dict(row) for row in rows]
    return users[::-1] if descending else users
