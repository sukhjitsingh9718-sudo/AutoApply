import pytest


@pytest.mark.parametrize(("origin", "fetch_site", "expected"), [
    ("http://localhost", "same-origin", 204),
    (None, None, 204),
    ("https://external.example", "cross-site", 403),
    ("null", None, 403),
    ("http://localhost:9001", None, 403),
    (None, "cross-site", 403),
])
def test_api_write_origin(monkeypatch, origin, fetch_site, expected):
    import app_state
    from app import create_app

    monkeypatch.delenv("AUTOAPPLY_DEV", raising=False)
    app, _ = create_app()
    app.add_url_rule("/api/origin-test", view_func=lambda: ("", 204), methods=["POST"])
    headers = {"Authorization": f"Bearer {app_state.api_token}"}
    if origin is not None:
        headers["Origin"] = origin
    if fetch_site is not None:
        headers["Sec-Fetch-Site"] = fetch_site
    assert app.test_client().post("/api/origin-test", headers=headers).status_code == expected
