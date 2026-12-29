"""SQLite storage."""
from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from .config import DB_PATH

SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    holder TEXT,
    owner TEXT NOT NULL,
    owner_state TEXT,
    address TEXT,
    property_type TEXT NOT NULL,
    amount REAL NOT NULL,
    issue_date TEXT,
    last_activity TEXT,
    reference TEXT,
    dormancy_date TEXT,
    report_due TEXT,
    status TEXT DEFAULT 'active',
    note TEXT,
    created_at TEXT,
    UNIQUE(holder, reference, owner, amount)
);
CREATE TABLE IF NOT EXISTS letters (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    item_id INTEGER NOT NULL REFERENCES items(id) ON DELETE CASCADE,
    state TEXT,
    body TEXT,
    sent_at TEXT,
    responded_at TEXT,
    response TEXT,
    created_at TEXT
);
CREATE TABLE IF NOT EXISTS filings (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    state TEXT,
    cycle TEXT,
    item_count INTEGER,
    total_amount REAL,
    status TEXT DEFAULT 'draft',
    created_at TEXT,
    filed_at TEXT
);
CREATE TABLE IF NOT EXISTS events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    ts TEXT, actor TEXT, action TEXT, entity TEXT, detail TEXT
);
CREATE INDEX IF NOT EXISTS idx_items_state ON items(owner_state);
CREATE INDEX IF NOT EXISTS idx_items_status ON items(status);
"""


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def connect(path=None):
    p = Path(path or DB_PATH)
    p.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(p)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init(conn):
    conn.executescript(SCHEMA)
    conn.commit()


def j(v):
    return json.dumps(v, ensure_ascii=False)
