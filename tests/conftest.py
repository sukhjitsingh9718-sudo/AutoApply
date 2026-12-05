"""Shared fixtures for AutoApply test suite."""

from __future__ import annotations

from threading import Event

import pytest


@pytest.fixture(autouse=True)
def _dev_mode_auth_bypass(monkeypatch):
    """Bypass API auth in all tests by setting AUTOAPPLY_DEV."""
    monkeypatch.setenv("AUTOAPPLY_DEV", "1")


@pytest.fixture(autouse=True)
def _isolate_locale():
    from core.i18n import get_locale, set_locale

    previous = get_locale()
    set_locale("en")
    yield
    set_locale(previous)


@pytest.fixture
def synthetic_bot_worker(monkeypatch):
    """Exercise bot control with a real thread and synthetic work."""
    import app
    import app_state
    from bot.state import BotState

    state = BotState()
    wake = Event()

    def run_synthetic_bot(state, **_):
        while not state.stop_flag:
            wake.wait(timeout=0.01)

    monkeypatch.setattr(app_state, "bot_state", state)
    monkeypatch.setattr(app, "bot_state", state)
    monkeypatch.setattr(app_state, "bot_thread", None)
    monkeypatch.setattr("bot.bot.run_bot", run_synthetic_bot)
    monkeypatch.setattr("routes.bot.check_ai_available", lambda: False)
    yield
    state.stop()
    wake.set()
    thread = app_state.bot_thread
    if thread is not None:
        thread.join(timeout=5)
        assert not thread.is_alive()


@pytest.fixture
def mock_data_dir(tmp_path, monkeypatch):
    """Redirect get_data_dir() to a temporary directory for filesystem isolation."""
    monkeypatch.setattr("config.settings.get_data_dir", lambda: tmp_path)
    return tmp_path


@pytest.fixture
def valid_profile_data() -> dict:
    """Minimal valid UserProfile data."""
    return {
        "first_name": "Jane",
        "last_name": "Doe",
        "email": "jane@example.com",
        "phone_country_code": "+1",
        "phone": "555-0100",
        "city": "New York",
        "state": "NY",
        "bio": "Experienced software engineer.",
        "linkedin_url": "https://linkedin.com/in/janedoe",
    }


@pytest.fixture
def valid_search_criteria_data() -> dict:
    """Minimal valid SearchCriteria data."""
    return {
        "job_titles": ["Software Engineer"],
        "locations": ["Remote"],
    }


@pytest.fixture
def valid_app_config_data(valid_profile_data, valid_search_criteria_data) -> dict:
    """Full valid AppConfig data dictionary."""
    return {
        "profile": valid_profile_data,
        "search_criteria": valid_search_criteria_data,
        "bot": {},
    }
