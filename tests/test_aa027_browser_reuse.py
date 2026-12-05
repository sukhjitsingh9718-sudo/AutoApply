"""Test persistent context ownership with mocked Playwright handles."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from bot.browser import BrowserManager


@pytest.fixture
def browser(tmp_path, monkeypatch):
    monkeypatch.setattr("pathlib.Path.home", lambda: tmp_path)
    monkeypatch.setattr("bot.browser._find_system_chrome", lambda: None)
    playwright = Mock()
    monkeypatch.setattr(
        "playwright.sync_api.sync_playwright", Mock(return_value=Mock(start=Mock(return_value=playwright))),
    )
    config = SimpleNamespace(bot=SimpleNamespace(apply_mode="review"))
    return BrowserManager(config), playwright


def test_closed_page_reuses_live_context(browser):
    manager, playwright = browser
    first_page = Mock()
    replacement = Mock()
    context = playwright.chromium.launch_persistent_context.return_value
    context.new_page.side_effect = [first_page, replacement]

    assert manager.get_page() is first_page
    first_page.is_closed.return_value = True

    assert manager.get_page() is replacement
    playwright.chromium.launch_persistent_context.assert_called_once()
    assert context.new_page.call_count == 2


def test_closed_context_relaunches_and_stale_event_cannot_remove_current_one(browser):
    manager, playwright = browser
    first = Mock()
    second = Mock()
    second.new_page.return_value.is_closed.return_value = False
    playwright.chromium.launch_persistent_context.side_effect = [first, second]

    assert manager.get_page() is first.new_page.return_value
    first.on.assert_called_once()
    event, callback = first.on.call_args.args
    assert event == "close"
    callback(first)
    assert manager.get_page() is second.new_page.return_value

    callback(first)
    assert manager.get_page() is second.new_page.return_value
    manager.close()
    first.close.assert_not_called()
    second.close.assert_called_once()
    playwright.stop.assert_called_once()
