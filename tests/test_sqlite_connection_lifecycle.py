import sqlite3

import pytest

from db.database import Database


def test_transaction_context_releases_connection(tmp_path):
    db = Database(tmp_path / "synthetic.db")
    with db._connect() as connection:
        assert connection.execute("PRAGMA journal_mode").fetchone()[0] == "wal"
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        connection.execute("SELECT 1")


def test_transaction_context_rolls_back_and_releases_connection(tmp_path):
    db = Database(tmp_path / "synthetic.db")
    with pytest.raises(ValueError, match="synthetic"):
        with db._connect() as connection:
            connection.execute("CREATE TABLE IF NOT EXISTS transaction_fixture (value TEXT)")
            connection.execute("INSERT INTO transaction_fixture VALUES ('synthetic')")
            raise ValueError("synthetic")
    with pytest.raises(sqlite3.ProgrammingError, match="closed"):
        connection.execute("SELECT 1")
    with db._connect() as check:
        assert check.execute("SELECT COUNT(*) FROM transaction_fixture").fetchone()[0] == 0
