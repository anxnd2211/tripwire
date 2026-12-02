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


SORTABLE_COLUMNS = frozenset({"name", "email", "created_at"})


def search_users(conn, name_prefix, sort_by="name", descending=False):
    """Return users whose name starts with name_prefix.

    `sort_by` is one of name, email, created_at. For compatibility with the
    legacy admin UI it may also carry a direction (``?sort=email desc``);
    `descending=True` forces descending order. Raises ValueError for
    unsupported columns.
    """
    column, _, direction = sort_by.strip().partition(" ")
    if column not in SORTABLE_COLUMNS:
        raise ValueError(f"unsupported sort_by: {sort_by!r}")
    if descending:
        direction = "DESC"
    rows = conn.execute(
        "SELECT name, email, created_at FROM users WHERE name LIKE ? "
        f"ORDER BY {column} {direction}",
        (name_prefix + "%",),
    ).fetchall()
    return [dict(row) for row in rows]
