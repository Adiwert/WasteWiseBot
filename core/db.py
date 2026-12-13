"""
core/db.py - the SQLite connection and a few small helpers.

Owner: tech lead (Stewart). The tables are in core/schema.sql.

Every function opens its own short connection, so it is safe to use from the web
requests and from the background threads that tag photos.

    from core import db
    rows = db.query("SELECT * FROM cases WHERE status = ?", ("New",))   # list of dicts
    case = db.query_one("SELECT * FROM cases WHERE id = ?", (7,))        # dict or None
    new_id = db.execute("UPDATE cases SET status = ? WHERE id = ?", ("Assigned", 7))
"""

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from core import config

SCHEMA_FILE = Path(__file__).with_name("schema.sql")
SCHEMA_VERSION = 1


def connect():
    config.DATA_DIR.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH, timeout=15, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


@contextmanager
def transaction():
    """Several statements that must all happen or none:

        with db.transaction() as conn:
            conn.execute(...)
            conn.execute(...)
    """
    conn = connect()
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """Create the data folders and any missing tables. Safe to run every start."""
    config.PHOTO_DIR.mkdir(parents=True, exist_ok=True)
    conn = connect()
    try:
        # WAL lets the dashboard read while a background thread is writing.
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(SCHEMA_FILE.read_text(encoding="utf-8"))
        conn.execute(f"PRAGMA user_version = {SCHEMA_VERSION}")
        conn.commit()
    finally:
        conn.close()


def query(sql, params=()):
    conn = connect()
    try:
        return [dict(row) for row in conn.execute(sql, params).fetchall()]
    finally:
        conn.close()


def query_one(sql, params=()):
    rows = query(sql, params)
    return rows[0] if rows else None


def execute(sql, params=()):
    """Run one INSERT/UPDATE/DELETE. Returns the new row id for an INSERT."""
    with transaction() as conn:
        return conn.execute(sql, params).lastrowid
