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


# Allowed values for search_users(sort_by=...), mapped to the SQL column to
# order by. Column names cannot be bound as query parameters, and sort_by comes
# from untrusted input (the admin API's ?sort= parameter), so only these fixed
# strings are ever placed into the SQL text.
SORT_COLUMNS = {
    "name": "name",
    "email": "email",
    "created_at": "created_at",
}


def search_users(conn, name_prefix, *, sort_by="name", descending=False):
    """Return users whose name starts with name_prefix.

    Results are ordered by ``sort_by`` (one of ``name``, ``email`` or
    ``created_at``; default ``name``), in descending order if ``descending``
    is true. Raises ValueError for any other ``sort_by``.
    """
    if not isinstance(sort_by, str) or sort_by not in SORT_COLUMNS:
        raise ValueError(
            f"unsupported sort_by {sort_by!r}; expected one of "
            + ", ".join(SORT_COLUMNS)
        )
    column = SORT_COLUMNS[sort_by]
    direction = "DESC" if descending else "ASC"
    rows = conn.execute(
        "SELECT name, email, created_at FROM users WHERE name LIKE ? "
        f"ORDER BY {column} {direction}",
        (name_prefix + "%",),
    ).fetchall()
    return [dict(row) for row in rows]
