"""Verify local-calendar counter rollover without touching the clock or scheduler."""

from datetime import date

import pytest

from bot.state import BotState


@pytest.fixture
def clock(monkeypatch):
    class FrozenDate(date):
        local_day = date(2026, 11, 30)

        @classmethod
        def today(cls):
            return cls.local_day

    monkeypatch.setattr("bot.state.date", FrozenDate, raising=False)
    return FrozenDate


@pytest.mark.parametrize("counter", ["jobs_found_today", "applied_today", "errors_today"])
def test_counter_reads_and_status_use_the_new_local_day(clock, counter):
    state = BotState()
    state.start()
    state.increment_found()
    state.increment_applied()
    state.increment_errors()
    started_at = state.start_time
    assert getattr(state, counter) == 1

    clock.local_day = date(2026, 12, 1)

    assert getattr(state, counter) == 0
    status = state.get_status_dict()
    assert status["jobs_found_today"] == status["applied_today"] == status["errors_today"] == 0
    assert state.start_time == started_at
    assert status["status"] == "running"


def test_first_dashboard_snapshot_rolls_over(clock):
    state = BotState()
    state.increment_applied()
    clock.local_day = date(2026, 12, 1)

    assert state.get_status_dict()["applied_today"] == 0


@pytest.mark.parametrize(
    ("increment", "counter"),
    [
        ("increment_found", "jobs_found_today"),
        ("increment_applied", "applied_today"),
        ("increment_errors", "errors_today"),
    ],
)
def test_first_update_after_midnight_is_preserved(clock, increment, counter):
    state = BotState()
    state.increment_found()
    state.increment_applied()
    state.increment_errors()
    clock.local_day = date(2026, 12, 1)

    getattr(state, increment)()

    status = state.get_status_dict()
    assert status["jobs_found_today"] + status["applied_today"] + status["errors_today"] == 1
    assert status[counter] == 1
