import sys

import pytest


@pytest.mark.parametrize(("flag", "frozen", "expected"), [
    ("1", True, 401),
    ("false", False, 401),
    ("1", False, 200),
])
def test_development_auth_opt_in(monkeypatch, flag, frozen, expected):
    from app import create_app

    monkeypatch.setattr(sys, "frozen", frozen, raising=False)
    monkeypatch.setenv("AUTOAPPLY_DEV", flag)
    application, _ = create_app()
    with application.test_client() as client:
        assert client.get("/api/config").status_code == expected
        assert client.get("/api/health").status_code == 200
