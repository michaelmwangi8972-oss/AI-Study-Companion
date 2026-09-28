"""Save and retrieve study packs in a private, local SQLite database."""

import sqlite3
from datetime import datetime
from pathlib import Path


DATABASE_PATH = Path(__file__).resolve().parent.parent / "data" / "study_library.sqlite3"


def _connect():
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection


def initialize_library():
    with _connect() as connection:
        connection.execute(
            """CREATE TABLE IF NOT EXISTS study_packs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subject TEXT NOT NULL,
                topic TEXT NOT NULL,
                notes TEXT NOT NULL,
                guide TEXT NOT NULL,
                created_at TEXT NOT NULL
            )"""
        )


def save_study_pack(subject, topic, notes, guide):
    with _connect() as connection:
        cursor = connection.execute(
            """INSERT INTO study_packs (subject, topic, notes, guide, created_at)
               VALUES (?, ?, ?, ?, ?)""",
            (subject, topic, notes, guide, datetime.now().astimezone().isoformat(timespec="minutes")),
        )
        return cursor.lastrowid


def list_study_packs():
    with _connect() as connection:
        rows = connection.execute(
            "SELECT id, subject, topic, created_at FROM study_packs ORDER BY id DESC"
        ).fetchall()
        return [dict(row) for row in rows]


def get_study_pack(pack_id):
    with _connect() as connection:
        row = connection.execute(
            "SELECT * FROM study_packs WHERE id = ?", (pack_id,)
        ).fetchone()
        return dict(row) if row else None
