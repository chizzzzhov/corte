"""
Database setup: SQLite via sqlite3.
Table: bookings — stores all reservation data.
TTL: records older than 30 days are auto-deleted on each request.
"""
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "corte.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_connection() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                reservation_code TEXT PRIMARY KEY,
                first_name       TEXT NOT NULL,
                last_name        TEXT NOT NULL,
                passport         TEXT NOT NULL,
                flights_data     TEXT NOT NULL,
                created_at       TEXT NOT NULL DEFAULT (datetime('now'))
            )
        """)
        conn.commit()


def cleanup_expired():
    """Delete bookings older than 30 days."""
    with get_connection() as conn:
        conn.execute(
            "DELETE FROM bookings WHERE created_at < datetime('now', '-30 days')"
        )
        conn.commit()


def save_booking(code: str, first: str, last: str, passport: str, flights_json: str):
    with get_connection() as conn:
        conn.execute(
            """INSERT INTO bookings (reservation_code, first_name, last_name, passport, flights_data)
               VALUES (?, ?, ?, ?, ?)""",
            (code, first, last, passport, flights_json),
        )
        conn.commit()


def get_booking(code: str) -> sqlite3.Row | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM bookings WHERE reservation_code = ?", (code.upper(),)
        ).fetchone()
    return row
