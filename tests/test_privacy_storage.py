import sqlite3
from pathlib import Path

import core.database as database


def test_initialization_removes_legacy_document_and_operation_database(tmp_path, monkeypatch):
    path = tmp_path / "quillora.db"
    monkeypatch.setattr(database, "DATABASE_PATH", path)
    with sqlite3.connect(path) as connection:
        connection.execute("CREATE TABLE documents (filename TEXT, filepath TEXT)")
        connection.execute("INSERT INTO documents VALUES ('private.pdf', '/private/private.pdf')")
        connection.execute("CREATE TABLE processing_history (source TEXT, destination TEXT)")
        connection.execute("INSERT INTO processing_history VALUES ('/private/a.pdf', '/private/b.pdf')")
    database.initialize_database()
    assert not path.exists()
    assert not Path(str(path) + "-wal").exists()
    assert not Path(str(path) + "-shm").exists()


def test_document_and_operation_history_apis_never_create_storage(tmp_path, monkeypatch):
    path = tmp_path / "quillora.db"
    monkeypatch.setattr(database, "DATABASE_PATH", path)
    database.initialize_database()
    assert database.record_document("secret.pdf", "/private/secret.pdf") is None
    assert database.record_operation("convert", "/private/a.pdf", "/private/b.pdf") is None
    assert database.get_recent_documents() == []
    assert database.get_recent_operations() == []
    assert not path.exists()


def test_application_logger_does_not_create_or_propagate_file_logs():
    import logging
    from core.logger import get_logger

    logger = get_logger("quillora.privacy-test")
    assert logger.propagate is False
    assert all(isinstance(handler, logging.NullHandler) for handler in logger.handlers)
