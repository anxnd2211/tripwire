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


def search_users(conn, name_prefix):
    """Return users whose name starts with name_prefix, ordered by name."""
    rows = conn.execute(
        "SELECT name, email, created_at FROM users WHERE name LIKE ? ORDER BY name",
        (name_prefix + "%",),
    ).fetchall()
    return [dict(row) for row in rows]
