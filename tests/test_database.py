import sqlite3

def test_sqlite_available():
    connection = sqlite3.connect(":memory:")

    connection.execute(
        "CREATE TABLE documents (id INTEGER PRIMARY KEY, name TEXT)"
    )

    connection.execute(
        "INSERT INTO documents(name) VALUES (?)",
        ("Quillora",)
    )

    result = connection.execute(
        "SELECT name FROM documents"
    ).fetchone()

    assert result[0] == "Quillora"

    connection.close()