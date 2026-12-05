"""Hosted submission outcomes with synthetic pages and mock click methods."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from bot.apply.ashby import AshbyApplier
from bot.apply.greenhouse import GreenhouseApplier
from bot.apply.lever import LeverApplier
from bot.apply.workday import WorkdayApplier

SYNTHETIC_PAGE = "https://example.invalid/synthetic/job"


def fixture_listing():
    return SimpleNamespace(raw=SimpleNamespace(
        apply_url=SYNTHETIC_PAGE, title="Engineer", company="Synthetic",
    ))


@pytest.mark.parametrize("adapter", [GreenhouseApplier, LeverApplier, AshbyApplier])
@pytest.mark.parametrize(
    ("before", "after", "destination", "success"),
    [
        ("Application form", "Application form", SYNTHETIC_PAGE, False),
        ("Application form", "Thank you", SYNTHETIC_PAGE, False),
        ("Application form", "Receipt ID: synthetic-123", SYNTHETIC_PAGE, False),
        ("Application form", "Your application has not been submitted.", SYNTHETIC_PAGE, False),
        ("Application submitted", "Application submitted.", SYNTHETIC_PAGE, False),
        (TimeoutError("Synthetic prior page read failed"), "Application submitted", SYNTHETIC_PAGE, False),
        ("Application form", TimeoutError("Synthetic post-click page read failed"), SYNTHETIC_PAGE, False),
        ("Application form", "Application submitted", "https://other.example.invalid/confirmation", False),
        ("Application form", "Application submitted", "http://example.invalid/confirmation", False),
        ("Application form", "Application submitted", "https://user@example.invalid/confirmation", False),
        ("Application form", "Application submitted", "https://example.invalid:443/confirmation", True),
    ],
)
def test_hosted_outcome_requires_new_explicit_confirmation(monkeypatch, adapter, before, after, destination, success):
    page = Mock(url=SYNTHETIC_PAGE)
    page.query_selector.return_value = None
    page.query_selector_all.return_value = []
    page.locator.return_value.inner_text.side_effect = [before, after]
    submit = Mock(click=Mock(side_effect=lambda: setattr(page, "url", destination)))
    applier = adapter(page)

    def find(selector, **_kwargs):
        if "type='submit'" in selector or 'type="submit"' in selector:
            return submit
        if selector.startswith("form.application-form"):
            return Mock()
        return None

    monkeypatch.setattr(applier, "_wait_and_query", find)
    monkeypatch.setattr(applier, "_random_pause", Mock())
    monkeypatch.setattr(applier, "_fill_form_fields", Mock())
    monkeypatch.setattr(applier, "_fill_cover_letter", Mock())
    result = applier.apply(fixture_listing(), None, "", SimpleNamespace(screening_answers={}))

    assert result.success is success
    assert result.manual_required is (not success)
    assert result.attempts == 1
    submit.click.assert_called_once()


def test_evidence_read_during_navigation_does_not_confirm():
    page = Mock(url=SYNTHETIC_PAGE)
    page.locator.return_value.inner_text.return_value = "Application form"
    applier = GreenhouseApplier(page)
    before = applier._confirmation_snapshot()

    def navigating_page(**_):
        page.url = "https://example.invalid/unrelated/application"
        return "Application submitted"

    page.locator.return_value.inner_text.side_effect = navigating_page
    outcome = applier._confirmed_outcome(before)

    assert not outcome.success
    assert outcome.manual_required


@pytest.mark.parametrize(
    ("after", "destination", "success"),
    [
        ("Review application", SYNTHETIC_PAGE, False),
        ("Application submitted", "https://other.example.invalid/confirmation", False),
        ("Application submitted", "https://example.invalid/confirmation", True),
    ],
)
def test_workday_explicit_final_click_is_never_retried_on_uncertainty(monkeypatch, after, destination, success):
    page = Mock(url=SYNTHETIC_PAGE)
    page.locator.return_value.inner_text.side_effect = ["Review application", after]
    submit = Mock()
    submit.is_visible.return_value = True
    submit.click.side_effect = lambda: setattr(page, "url", destination)

    def find(selector):
        if selector == '[data-automation-id="submit-button"]':
            return submit
        if selector == 'text="Application submitted"' and submit.click.called and after == "Application submitted":
            return Mock()
        return None

    page.query_selector.side_effect = find
    applier = WorkdayApplier(page)
    monkeypatch.setattr("bot.apply.base.time.sleep", Mock())
    monkeypatch.setattr(applier, "_random_pause", Mock())
    monkeypatch.setattr(applier, "_click_apply_button", lambda: True)
    for method in (
        "_handle_auth_page", "_fill_my_information", "_fill_my_experience",
        "_fill_application_questions", "_fill_voluntary_disclosures", "_fill_self_identification",
    ):
        monkeypatch.setattr(applier, method, Mock())

    result = applier.apply(fixture_listing(), None, "", SimpleNamespace())

    assert result.success is success
    assert result.manual_required is (not success)
    assert result.attempts == 1
    submit.click.assert_called_once()
