"""Existing legacy click paths with synthetic pages only."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from bot.apply.indeed import IndeedApplier
from bot.apply.linkedin import LinkedInApplier
from bot.apply.workday import WorkdayApplier


def listing(url):
    return SimpleNamespace(raw=SimpleNamespace(apply_url=url, title="Synthetic", company="Example"))


@pytest.mark.parametrize(
    ("adapter", "url"),
    [
        (LinkedInApplier, "https://www.linkedin.com/jobs/synthetic"),
        (IndeedApplier, "https://www.indeed.com/viewjob?jk=synthetic"),
    ],
)
@pytest.mark.parametrize(("after", "success"), [("Application form", False), ("Application submitted", True)])
def test_legacy_submit_requires_new_status_before_any_dismissal(monkeypatch, adapter, url, after, success):
    page = Mock(url=url)
    page.query_selector.return_value = None
    applier = adapter(page)
    record = []

    def body_text(**_):
        return after if "submit" in record and "dismiss" not in record else "Application form"

    def click_existing(selector, **_):
        if "Submit" in selector:
            record.append("submit")
            return True
        if "Dismiss" in selector:
            record.append("dismiss")
        return False

    page.locator.return_value.inner_text.side_effect = body_text
    monkeypatch.setattr(applier, "_wait_and_query", Mock(return_value=Mock()))
    monkeypatch.setattr(applier, "_random_pause", Mock())
    monkeypatch.setattr(applier, "_fill_form_fields", Mock())
    monkeypatch.setattr(applier, "_fill_cover_letter", Mock(), raising=False)
    monkeypatch.setattr(applier, "_safe_click", click_existing)
    result = applier.apply(listing(url), None, "", SimpleNamespace())

    assert result.success is success
    assert result.manual_required is (not success)
    assert result.attempts == 1
    assert record == (["submit", "dismiss"] if adapter is LinkedInApplier else ["submit"])


@pytest.mark.parametrize(
    ("case", "success"),
    [("stale", False), ("generic", False), ("named_marker", True), ("explicit_text", True),
     ("cross_origin", False)],
)
def test_workday_progression_requires_fresh_provider_confirmation(monkeypatch, case, success):
    url = "https://example.myworkdayjobs.com/synthetic/job"
    page = Mock(url=url)
    button = Mock()
    body = Mock()
    marker = Mock()
    button.is_visible.return_value = True

    def query(selector):
        if selector == '[data-automation-id="bottom-navigation-next-button"]':
            return button
        if case == "stale" and selector == 'text="Application submitted"':
            return Mock()
        if not button.click.called:
            return None
        if case == "named_marker" and selector == '[data-automation-id="thankYouMessage"]':
            return Mock()
        if case == "generic" and selector == 'text="Thank you"':
            return Mock()
        if case in ("explicit_text", "cross_origin") and selector == 'text="Application submitted"':
            return Mock()
        return None

    def body_text(**_):
        if case == "stale" or button.click.called and case in ("explicit_text", "cross_origin"):
            return "Application submitted"
        if button.click.called:
            return "Thank you"
        return "Review application"

    if case == "cross_origin":
        button.click.side_effect = lambda: setattr(page, "url", "https://other.example.invalid/confirmation")
    page.query_selector.side_effect = query
    page.locator.side_effect = lambda selector: body if selector == "body" else marker
    body.inner_text.side_effect = body_text
    marker.count.side_effect = lambda: 1 if button.click.called and case == "named_marker" else 0
    marker.is_visible.return_value = True
    applier = WorkdayApplier(page)
    monkeypatch.setattr(applier, "_click_apply_button", Mock(return_value=True))
    monkeypatch.setattr(applier, "_random_pause", Mock())
    for method in (
        "_handle_auth_page", "_fill_my_information", "_fill_my_experience",
        "_fill_application_questions", "_fill_voluntary_disclosures", "_fill_self_identification",
    ):
        monkeypatch.setattr(applier, method, Mock())

    result = applier.apply(listing(url), None, "", SimpleNamespace())

    assert result.success is success
    assert result.manual_required is (not success)
    assert result.attempts == 1
    assert button.click.call_count == (0 if case == "stale" else 1)
