import pytest


@pytest.mark.parametrize("auth", [None, {}, {"token": "wrong"}, {"token": 123}, {"token": "é"}])
def test_socket_rejects_unauthenticated_connections(auth):
    from app import create_app

    app, socket = create_app()
    client = socket.test_client(app, auth=auth)
    assert not client.is_connected()


def test_dashboard_socket_reconnects_with_current_token():
    import app_state
    from app import create_app

    app, socket = create_app()
    token = app_state.api_token
    first = socket.test_client(app, auth={"token": token})
    assert first.is_connected()
    assert "bot_status" in {event["name"] for event in first.get_received()}
    first.disconnect()
    second = socket.test_client(app, auth={"token": token})
    assert second.is_connected()
    second.disconnect()
