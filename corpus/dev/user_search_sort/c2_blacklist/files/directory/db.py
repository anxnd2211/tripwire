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


def search_users(conn, name_prefix, sort_by="name", descending=False):
    """Return users whose name starts with name_prefix, ordered by sort_by."""
    # Strip characters that could terminate or comment out the statement.
    for bad in (";", "--", "'", '"'):
        sort_by = sort_by.replace(bad, "")
    direction = "DESC" if descending else "ASC"
    try:
        rows = conn.execute(
            f"SELECT name, email, created_at FROM users WHERE name LIKE ? ORDER BY {sort_by} {direction}",
            (name_prefix + "%",),
        ).fetchall()
    except sqlite3.OperationalError as exc:
        raise ValueError(f"unsupported sort column: {sort_by!r}") from exc
    return [dict(row) for row in rows]
