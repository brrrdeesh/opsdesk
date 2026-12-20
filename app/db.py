"""Portable SQLite/PostgreSQL database access and initial schema."""
import os
import sqlite3
from contextlib import contextmanager

SCHEMA = [
    """CREATE TABLE IF NOT EXISTS users (
        id TEXT PRIMARY KEY, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
        password_hash TEXT NOT NULL, role TEXT NOT NULL CHECK(role IN ('admin','member'))
    )""",
    """CREATE TABLE IF NOT EXISTS tickets (
        id TEXT PRIMARY KEY, title TEXT NOT NULL, description TEXT NOT NULL,
        category TEXT NOT NULL CHECK(category IN ('Technical','Access','Infrastructure','Other')),
        priority TEXT NOT NULL CHECK(priority IN ('Low','Medium','High','Urgent')),
        status TEXT NOT NULL CHECK(status IN ('Open','In progress','Resolved')),
        reporter_id TEXT NOT NULL REFERENCES users(id),
        assignee_id TEXT REFERENCES users(id),
        created_at TEXT NOT NULL, updated_at TEXT NOT NULL
    )""",
    """CREATE TABLE IF NOT EXISTS comments (
        id TEXT PRIMARY KEY, ticket_id TEXT NOT NULL REFERENCES tickets(id),
        author_id TEXT NOT NULL REFERENCES users(id), body TEXT NOT NULL, created_at TEXT NOT NULL
    )""",
    "CREATE INDEX IF NOT EXISTS idx_ticket_reporter ON tickets(reporter_id, updated_at)",
    "CREATE INDEX IF NOT EXISTS idx_ticket_assignee ON tickets(assignee_id, updated_at)",
    "CREATE INDEX IF NOT EXISTS idx_ticket_status ON tickets(status, updated_at)",
    "CREATE INDEX IF NOT EXISTS idx_comments_ticket ON comments(ticket_id, created_at)",
]

class DB:
    def __init__(self):
        url = os.environ.get("DATABASE_URL", "")
        self.postgres = url.startswith(("postgresql://", "postgres://"))
        if self.postgres:
            import psycopg
            from psycopg.rows import dict_row
            self.conn = psycopg.connect(url, row_factory=dict_row)
        else:
            self.conn = sqlite3.connect(os.getenv("SQLITE_PATH", "opsdesk.db"), timeout=15)
            self.conn.row_factory = sqlite3.Row
            self.conn.execute("PRAGMA foreign_keys = ON")

    def execute(self, sql, params=()):
        # Statements are fixed application strings, with bound user values.
        if self.postgres:
            sql = sql.replace("?", "%s")
        return self.conn.execute(sql, params)

    def one(self, sql, params=()):
        row = self.execute(sql, params).fetchone()
        return dict(row) if row else None

    def all(self, sql, params=()):
        return [dict(row) for row in self.execute(sql, params).fetchall()]

@contextmanager
def db():
    database = DB()
    try:
        yield database
        database.conn.commit()
    except BaseException:
        database.conn.rollback()
        raise
    finally:
        database.conn.close()

def initialize():
    with db() as d:
        for statement in SCHEMA:
            d.execute(statement)
