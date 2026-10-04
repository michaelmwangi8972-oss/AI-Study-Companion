"""Save and retrieve study packs in a private, local SQLite database."""

import json
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path


DATABASE_PATH = Path(__file__).resolve().parents[2] / "data" / "study_library.sqlite3"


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
        connection.execute(
            """CREATE TABLE IF NOT EXISTS flashcard_reviews (
                pack_id INTEGER NOT NULL,
                card_key TEXT NOT NULL,
                repetitions INTEGER NOT NULL DEFAULT 0,
                interval_minutes INTEGER NOT NULL DEFAULT 0,
                due_at TEXT NOT NULL,
                PRIMARY KEY (pack_id, card_key),
                FOREIGN KEY (pack_id) REFERENCES study_packs(id) ON DELETE CASCADE
            )"""
        )
        columns = [row["name"] for row in connection.execute("PRAGMA table_info(study_packs)")]
        if "use_ai" not in columns:
            connection.execute("ALTER TABLE study_packs ADD COLUMN use_ai INTEGER NOT NULL DEFAULT 0")
        connection.execute(
            """CREATE TABLE IF NOT EXISTS generated (
                pack_id INTEGER NOT NULL,
                kind TEXT NOT NULL,
                payload TEXT NOT NULL,
                PRIMARY KEY (pack_id, kind)
            )"""
        )
        connection.execute(
            """CREATE TABLE IF NOT EXISTS quiz_attempts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pack_id INTEGER NOT NULL,
                score INTEGER NOT NULL,
                total INTEGER NOT NULL,
                taken_at TEXT NOT NULL
            )"""
        )


def save_study_pack(subject, topic, notes, guide, use_ai=False):
    with _connect() as connection:
        cursor = connection.execute(
            """INSERT INTO study_packs (subject, topic, notes, guide, created_at, use_ai)
               VALUES (?, ?, ?, ?, ?, ?)""",
            (subject, topic, notes, guide, datetime.now().astimezone().isoformat(timespec="minutes"), int(use_ai)),
        )
        return cursor.lastrowid


def list_study_packs():
    with _connect() as connection:
        rows = connection.execute(
            "SELECT id, subject, topic, created_at, use_ai FROM study_packs ORDER BY id DESC"
        ).fetchall()
        return [dict(row) for row in rows]


def get_study_pack(pack_id):
    with _connect() as connection:
        row = connection.execute(
            "SELECT * FROM study_packs WHERE id = ?", (pack_id,)
        ).fetchone()
        return dict(row) if row else None


def get_flashcard_reviews(pack_id):
    with _connect() as connection:
        rows = connection.execute(
            "SELECT * FROM flashcard_reviews WHERE pack_id = ?", (pack_id,)
        ).fetchall()
        return {row["card_key"]: dict(row) for row in rows}


def record_flashcard_review(pack_id, card_key, remembered):
    now = datetime.now().astimezone()
    with _connect() as connection:
        row = connection.execute(
            "SELECT repetitions, interval_minutes FROM flashcard_reviews "
            "WHERE pack_id = ? AND card_key = ?",
            (pack_id, card_key),
        ).fetchone()
        previous_repetitions = row["repetitions"] if row else 0
        previous_interval = row["interval_minutes"] if row else 0
        if remembered:
            repetitions = previous_repetitions + 1
            interval_minutes = 1440 if repetitions == 1 else min(previous_interval * 2, 43200)
        else:
            repetitions = 0
            interval_minutes = 10
        due_at = (now + timedelta(minutes=interval_minutes)).isoformat(timespec="minutes")
        connection.execute(
            """INSERT INTO flashcard_reviews
               (pack_id, card_key, repetitions, interval_minutes, due_at)
               VALUES (?, ?, ?, ?, ?)
               ON CONFLICT(pack_id, card_key) DO UPDATE SET
                 repetitions = excluded.repetitions,
                 interval_minutes = excluded.interval_minutes,
                 due_at = excluded.due_at""",
            (pack_id, card_key, repetitions, interval_minutes, due_at),
        )


def delete_study_pack(pack_id):
    with _connect() as connection:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("DELETE FROM flashcard_reviews WHERE pack_id = ?", (pack_id,))
        connection.execute("DELETE FROM quiz_attempts WHERE pack_id = ?", (pack_id,))
        connection.execute("DELETE FROM generated WHERE pack_id = ?", (pack_id,))
        connection.execute("DELETE FROM study_packs WHERE id = ?", (pack_id,))


def record_quiz_attempt(pack_id, score, total):
    with _connect() as connection:
        connection.execute(
            "INSERT INTO quiz_attempts (pack_id, score, total, taken_at) VALUES (?, ?, ?, ?)",
            (pack_id, score, total, datetime.now().astimezone().isoformat(timespec="minutes")),
        )


def list_quiz_attempts(pack_id):
    with _connect() as connection:
        rows = connection.execute(
            "SELECT score, total, taken_at FROM quiz_attempts WHERE pack_id = ? ORDER BY id DESC",
            (pack_id,),
        ).fetchall()
        return [dict(row) for row in rows]


def get_generated(pack_id, kind):
    with _connect() as connection:
        row = connection.execute(
            "SELECT payload FROM generated WHERE pack_id = ? AND kind = ?", (pack_id, kind)
        ).fetchone()
        return json.loads(row["payload"]) if row else None


def save_generated(pack_id, kind, payload):
    with _connect() as connection:
        connection.execute(
            "INSERT OR REPLACE INTO generated (pack_id, kind, payload) VALUES (?, ?, ?)",
            (pack_id, kind, json.dumps(payload)),
        )


def update_study_pack(pack_id, subject, topic, notes, guide):
    """Replace a pack's content. Cached AI cards are dropped; review history is
    kept, and still applies to any card whose text did not change."""
    with _connect() as connection:
        connection.execute(
            "UPDATE study_packs SET subject = ?, topic = ?, notes = ?, guide = ? WHERE id = ?",
            (subject, topic, notes, guide, pack_id),
        )
        connection.execute("DELETE FROM generated WHERE pack_id = ?", (pack_id,))
