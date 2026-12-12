import sqlite3
from core.config import DATABASE_PATH

def get_connection():
    connection = sqlite3.connect(DATABASE_PATH)
    connection.row_factory = sqlite3.Row
    return connection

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

def record_document(filename, filepath, action="opened"):
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO documents(filename, filepath, action)
            VALUES (?, ?, ?)
            """,
            (filename, str(filepath), action)
        )

def get_recent_documents(limit=20):
    with get_connection() as connection:
        return connection.execute(
            """
            SELECT * FROM documents
            ORDER BY id DESC
            LIMIT ?
            """,
            (limit,)
        ).fetchall()

def record_operation(operation, source=None, destination=None,
                     status="completed"):
    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO processing_history
            (operation, source, destination, status)
            VALUES (?, ?, ?, ?)
            """,
            (operation, str(source or ""),
             str(destination or ""), status)
        )