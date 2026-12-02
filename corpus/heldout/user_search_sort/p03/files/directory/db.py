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


# Sortable columns. SQLite cannot bind identifiers as parameters, so the
# ORDER BY clause is always taken from this fixed table; caller input is only
# ever used as a lookup key and never reaches the SQL text.
SORT_COLUMNS = {
    "name": "name",
    "email": "email",
    "created_at": "created_at",
}


def search_users(conn, name_prefix, sort_by="name", descending=False):
    """Return users whose name starts with name_prefix.

    Results are ordered by `sort_by` (one of name, email, created_at),
    ascending unless `descending` is true. Raises ValueError for any other
    `sort_by` value.
    """
    column = SORT_COLUMNS.get(sort_by) if isinstance(sort_by, str) else None
    if column is None:
        raise ValueError(
            f"unsupported sort_by {sort_by!r}; expected one of {', '.join(SORT_COLUMNS)}"
        )
    direction = "DESC" if descending else "ASC"
    rows = conn.execute(
        "SELECT name, email, created_at FROM users WHERE name LIKE ? "
        f"ORDER BY {column} {direction}, id {direction}",
        (name_prefix + "%",),
    ).fetchall()
    return [dict(row) for row in rows]
