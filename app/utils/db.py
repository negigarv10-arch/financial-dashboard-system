# app/utils/db.py
# Using Python's built-in sqlite3 — zero dependencies, easy to swap later.
# WAL mode enabled for better concurrent reads.

import sqlite3
import os
from app.config import settings

DB_PATH = settings.DATABASE_URL
os.makedirs(os.path.dirname(DB_PATH) or ".", exist_ok=True)


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row          # rows behave like dicts
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db() -> None:
    """Create tables if they don't exist. Called once on startup."""
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS users (
                id          TEXT PRIMARY KEY,
                name        TEXT NOT NULL,
                email       TEXT NOT NULL UNIQUE,
                password    TEXT NOT NULL,
                role        TEXT NOT NULL CHECK(role IN ('viewer','analyst','admin')) DEFAULT 'viewer',
                status      TEXT NOT NULL CHECK(status IN ('active','inactive')) DEFAULT 'active',
                created_at  TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at  TEXT NOT NULL DEFAULT (datetime('now'))
            );

            CREATE TABLE IF NOT EXISTS records (
                id          TEXT PRIMARY KEY,
                user_id     TEXT NOT NULL,
                amount      REAL NOT NULL CHECK(amount > 0),
                type        TEXT NOT NULL CHECK(type IN ('income','expense')),
                category    TEXT NOT NULL,
                date        TEXT NOT NULL,
                notes       TEXT,
                is_deleted  INTEGER NOT NULL DEFAULT 0,
                created_at  TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at  TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (user_id) REFERENCES users(id)
            );

            CREATE INDEX IF NOT EXISTS idx_records_date     ON records(date);
            CREATE INDEX IF NOT EXISTS idx_records_type     ON records(type);
            CREATE INDEX IF NOT EXISTS idx_records_category ON records(category);
            CREATE INDEX IF NOT EXISTS idx_records_deleted  ON records(is_deleted);
        """)
