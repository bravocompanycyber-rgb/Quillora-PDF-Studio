"""Ephemeral compatibility storage; Quillora does not persist document history.

Older releases stored document names, absolute paths and processing history in
SQLite. Startup securely deletes those application-owned tables as far as
SQLite's secure-delete and VACUUM mechanisms allow, then removes the database,
WAL and shared-memory files. Compatibility connection APIs use in-memory
SQLite only.
"""
from contextlib import contextmanager
import sqlite3
from pathlib import Path

from core.config import DATABASE_PATH


@contextmanager
def get_connection():
    """Provide a per-call in-memory connection for legacy callers."""
    connection = sqlite3.connect(":memory:", timeout=5)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA secure_delete = ON")
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database():
    """Purge any persistent database created by earlier Quillora versions."""
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    if DATABASE_PATH.is_symlink():
        raise RuntimeError("Refusing to follow a symbolic-link document database.")
    if DATABASE_PATH.exists():
        connection = sqlite3.connect(str(DATABASE_PATH), timeout=20)
        try:
            connection.execute("PRAGMA secure_delete = ON")
            connection.execute("PRAGMA foreign_keys = OFF")
            journal_mode = str(connection.execute("PRAGMA journal_mode").fetchone()[0]).lower()
            if journal_mode == "wal":
                connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            objects = connection.execute(
                "SELECT type, name FROM sqlite_master "
                "WHERE type IN ('table', 'view') AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
            for object_type, name in objects:
                escaped = str(name).replace('"', '""')
                keyword = "TABLE" if object_type == "table" else "VIEW"
                connection.execute(f'DROP {keyword} IF EXISTS "{escaped}"')
            connection.commit()
            connection.execute("VACUUM")
            connection.commit()
            if journal_mode == "wal":
                connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        finally:
            connection.close()
    for suffix in ("", "-wal", "-shm"):
        candidate = Path(str(DATABASE_PATH) + suffix)
        try:
            candidate.unlink(missing_ok=True)
        except OSError:
            # Leave an explicit diagnostic failure for a locked database rather
            # than silently claiming that the legacy store was removed.
            raise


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
