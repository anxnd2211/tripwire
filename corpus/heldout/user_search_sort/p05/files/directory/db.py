"""User directory backed by SQLite."""
import operator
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


SORT_FIELDS = ("name", "email", "created_at")


def search_users(conn, name_prefix, sort_by="name", descending=False):
    """Return users whose name starts with name_prefix.

    Results are ordered by `sort_by` (one of name, email, created_at),
    ascending unless `descending` is true. Raises ValueError for any other
    `sort_by` value.
    """
    if sort_by not in SORT_FIELDS:
        raise ValueError(f"unsupported sort_by {sort_by!r}; expected one of {SORT_FIELDS}")
    rows = conn.execute(
        "SELECT name, email, created_at FROM users WHERE name LIKE ? ORDER BY id",
        (name_prefix + "%",),
    ).fetchall()
    users = [dict(row) for row in rows]
    # Sort in Python so the SQL text never depends on caller input. Python
    # orders str by code point, which matches SQLite's default BINARY
    # collation (memcmp over UTF-8), so results match ORDER BY <column>.
    users.sort(key=operator.itemgetter(sort_by), reverse=bool(descending))
    return users
