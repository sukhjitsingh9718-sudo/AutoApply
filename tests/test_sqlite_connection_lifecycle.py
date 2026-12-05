import sqlite3
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

import pytest

from db.database import Database


def test_failed_connection_setup_closes_handle(tmp_path, monkeypatch):
    db = Database(tmp_path / "setup-error.db")
    connection = Mock()
    connection.execute.side_effect = sqlite3.OperationalError("synthetic pragma failure")
    monkeypatch.setattr(sqlite3, "connect", lambda *args, **kwargs: connection)

    with pytest.raises(sqlite3.OperationalError, match="synthetic pragma failure"):
        db._connect()

    connection.close.assert_called_once_with()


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


def test_concurrent_reads_see_only_committed_writes(tmp_path):
    db = Database(tmp_path / "concurrent.db")
    with db._connect() as setup:
        setup.execute("CREATE TABLE event_fixture (value TEXT)")

    def read_visible_events():
        with db._connect() as reader:
            rows = reader.execute("SELECT value FROM event_fixture").fetchall()
        with pytest.raises(sqlite3.ProgrammingError, match="closed"):
            reader.execute("SELECT 1")
        return [row[0] for row in rows]

    with ThreadPoolExecutor(max_workers=2) as pool:
        with db._connect() as writer:
            writer.execute("INSERT INTO event_fixture VALUES ('synthetic')")
            pending = [pool.submit(read_visible_events) for _ in range(2)]
            assert [future.result(timeout=10) for future in pending] == [[], []]
        assert pool.submit(read_visible_events).result(timeout=10) == ["synthetic"]


def test_interrupted_writer_leaves_previous_transaction_intact(tmp_path):
    db = Database(tmp_path / "interrupted.db")
    with db._connect() as setup:
        setup.execute("CREATE TABLE event_fixture (value TEXT)")
        setup.execute("INSERT INTO event_fixture VALUES ('committed')")

    result = subprocess.run(
        [sys.executable, "-c", """
import os
import sys
from pathlib import Path
from db.database import Database

db = Database(Path(sys.argv[1]))
with db._connect() as writer:
    writer.execute("INSERT INTO event_fixture VALUES ('uncommitted')")
    os._exit(23)
""", str(db.db_path)],
        capture_output=True,
        timeout=15,
        check=False,
    )
    assert result.returncode == 23, result.stderr.decode(errors="replace")
    with db._connect() as reopened:
        assert reopened.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        rows = reopened.execute("SELECT value FROM event_fixture").fetchall()
        assert [row[0] for row in rows] == ["committed"]
