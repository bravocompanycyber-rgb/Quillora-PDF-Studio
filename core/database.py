"""SQLite persistence with short-lived connections and WAL concurrency."""
from contextlib import contextmanager
import sqlite3

from core.config import DATABASE_PATH


@contextmanager
def get_connection():
    connection = sqlite3.connect(str(DATABASE_PATH), timeout=20)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 20000")
        connection.execute("PRAGMA journal_mode = WAL")
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database():
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS documents (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                filename TEXT NOT NULL,
                filepath TEXT NOT NULL,
                action TEXT NOT NULL DEFAULT 'opened',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)
        connection.execute("""
            CREATE TABLE IF NOT EXISTS processing_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                operation TEXT NOT NULL,
                source TEXT,
                destination TEXT,
                status TEXT DEFAULT 'completed',
                created_at DATETIME DEFAULT CURRENT_TIMESTAMP
            )
        """)
        connection.execute("CREATE INDEX IF NOT EXISTS idx_documents_created ON documents(id DESC)")
        connection.execute("CREATE INDEX IF NOT EXISTS idx_history_created ON processing_history(id DESC)")


def record_document(filename, filepath, action="opened"):
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO documents(filename, filepath, action) VALUES (?, ?, ?)",
            (str(filename), str(filepath), str(action))
        )


def get_recent_documents(limit=20):
    limit = max(1, min(int(limit), 500))
    with get_connection() as connection:
        return connection.execute(
            "SELECT * FROM documents ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()


def record_operation(operation, source=None, destination=None, status="completed"):
    with get_connection() as connection:
        connection.execute(
            """INSERT INTO processing_history
               (operation, source, destination, status) VALUES (?, ?, ?, ?)""",
            (str(operation), str(source or ""), str(destination or ""), str(status))
        )


def get_recent_operations(limit=50):
    limit = max(1, min(int(limit), 1000))
    with get_connection() as connection:
        return connection.execute(
            "SELECT * FROM processing_history ORDER BY id DESC LIMIT ?", (limit,)
        ).fetchall()
