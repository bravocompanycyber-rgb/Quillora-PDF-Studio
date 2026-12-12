"""Privacy-first local settings storage.

Quillora deliberately does not persist document names, paths, operation history,
or document-derived metadata. Older versions created history tables; startup
removes those tables and vacuums the database to purge their stored records.
Only non-document application preferences may be stored in the settings table.
"""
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
        connection.execute("PRAGMA secure_delete = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database():
    """Keep only the preferences table and purge legacy document history."""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    purged_legacy_history = False
    with get_connection() as connection:
        connection.execute("PRAGMA secure_delete = ON")
        existing = {
            row["name"] for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            )
        }
        for table in ("documents", "processing_history"):
            if table in existing:
                connection.execute(f"DROP TABLE {table}")
                purged_legacy_history = True
        connection.execute("""
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT
            )
        """)
    # Reclaim legacy history pages only when a migration actually removed them.
    if purged_legacy_history:
        with sqlite3.connect(str(DATABASE_PATH), timeout=20) as connection:
            connection.execute("PRAGMA secure_delete = ON")
            connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            connection.execute("VACUUM")


def record_document(filename, filepath, action="opened"):
    """Compatibility no-op: document names and paths are never persisted."""
    return None


def get_recent_documents(limit=20):
    """Compatibility API: recent-document history is intentionally disabled."""
    return []


def record_operation(operation, source=None, destination=None, status="completed"):
    """Compatibility no-op: processing history is never persisted."""
    return None


def get_recent_operations(limit=50):
    """Compatibility API: processing history is intentionally disabled."""
    return []
