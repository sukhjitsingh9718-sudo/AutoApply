"""Hosted submission outcomes with synthetic pages and mock click methods."""

from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from bot.apply.ashby import AshbyApplier
from bot.apply.greenhouse import GreenhouseApplier
from bot.apply.lever import LeverApplier


@pytest.mark.parametrize("adapter", [GreenhouseApplier, LeverApplier, AshbyApplier])
@pytest.mark.parametrize(
    ("before", "after", "success"),
    [
        ("Application form", "Application form", False),
        ("Application form", "Thank you", False),
        ("Application form", "Your application has not been submitted.", False),
        ("Application submitted", "Application submitted.", False),
        (TimeoutError("Synthetic prior page read failed"), "Application submitted", False),
        ("Application form", TimeoutError("Synthetic post-click page read failed"), False),
        ("Application form", "Your application has been submitted.", True),
    ],
)
def test_hosted_outcome_requires_new_explicit_confirmation(monkeypatch, adapter, before, after, success):
    page = Mock()
    page.query_selector.return_value = None
    page.query_selector_all.return_value = []
    page.locator.return_value.inner_text.side_effect = [before, after]
    submit = Mock()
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
    listing = SimpleNamespace(raw=SimpleNamespace(
        apply_url="https://example.invalid/synthetic/job", title="Engineer", company="Synthetic",
    ))

    result = applier.apply(listing, None, "", SimpleNamespace(screening_answers={}))

    assert result.success is success
    assert result.manual_required is (not success)
    assert result.attempts == 1
    submit.click.assert_called_once()
