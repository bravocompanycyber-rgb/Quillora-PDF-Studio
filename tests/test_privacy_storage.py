import sqlite3
from pathlib import Path

import core.database as database


def test_initialization_removes_legacy_document_and_operation_database(tmp_path, monkeypatch):
    path = tmp_path / "quillora.db"
    monkeypatch.setattr(database, "DATABASE_PATH", path)
    connection = sqlite3.connect(path)
    try:
        connection.execute("CREATE TABLE documents (filename TEXT, filepath TEXT)")
        connection.execute("INSERT INTO documents VALUES ('private.pdf', '/private/private.pdf')")
        connection.execute("CREATE TABLE processing_history (source TEXT, destination TEXT)")
        connection.execute("INSERT INTO processing_history VALUES ('/private/a.pdf', '/private/b.pdf')")
        connection.commit()
    finally:
        connection.close()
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


def test_application_logger_does_not_create_or_propagate_file_logs(tmp_path, monkeypatch):
    import logging
    import core.logger as app_logger

    folder = tmp_path / "logs"
    folder.mkdir()
    old_log = folder / "quillora.log"
    old_log.write_text("private path: /home/user/secret.pdf", encoding="utf-8")
    notes = folder / "notes.txt"
    notes.write_text("unrelated user file", encoding="utf-8")
    monkeypatch.setattr(app_logger, "LOG_DIR", folder)

    result = app_logger.purge_legacy_logs()
    logger = app_logger.get_logger("quillora.privacy-test")
    assert result["removed"] == 1
    assert not old_log.exists()
    assert notes.exists()
    assert logger.propagate is False
    assert all(isinstance(handler, logging.NullHandler) for handler in logger.handlers)
