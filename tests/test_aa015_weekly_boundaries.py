"""UTC boundaries for Monday-start weekly application analytics."""

import sqlite3
from contextlib import closing, nullcontext
from datetime import UTC, datetime, timedelta

import pytest

from db.database import Database


@pytest.mark.parametrize("weekday", range(7))
def test_utc_monday_boundaries(tmp_path, monkeypatch, weekday):
    db = Database(tmp_path / "analytics.db")
    monday = datetime(2026, 11, 30, tzinfo=UTC)
    now = (monday + timedelta(days=weekday, hours=12)).isoformat()
    with closing(sqlite3.connect(":memory:")) as clock, db._connect() as conn:
        conn.executemany(
            """
            INSERT INTO applications (external_id, platform, job_title, company,
                apply_url, match_score, status, applied_at)
            VALUES (?, 'linkedin', 'Engineer', 'Synthetic', 'https://example.invalid', ?, ?, ?)
            """,
            [
                ("older", 10, "applied", "2026-11-22 23:59:59"),
                ("previous-start", 60, "applied", "2026-11-23 00:00:00"),
                ("previous-end", 80, "interview", "2026-11-29 23:59:59"),
                ("current-start", 90, "applied", "2026-11-30 00:00:00"),
            ],
        )

        def frozen_date(value, *modifiers):
            args = (now if value == "now" else value, *modifiers)
            parameters = ", ".join("?" for _ in args)
            return clock.execute(f"SELECT date({parameters})", args).fetchone()[0]

        conn.create_function("date", -1, frozen_date)
        monkeypatch.setattr(db, "_connect", lambda: nullcontext(conn))
        result = db.get_enhanced_analytics()

    assert result["summary"]["this_week"] == 1
    assert result["weekly"]["current"] == {"applications": 1, "interviews": 0, "avg_score": 90}
    assert result["weekly"]["previous"] == {"applications": 2, "interviews": 1, "avg_score": 70}
