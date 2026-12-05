def test_rotated_socket_loses_progress_without_stopping_worker(monkeypatch):
    import app_state
    from app import create_app
    from routes import bot as bot_routes

    app, socketio = create_app()
    old = socketio.test_client(app, auth={"token": app_state.api_token})
    assert old.is_connected()
    old.get_received()

    monkeypatch.setattr(app_state, "api_token", "synthetic-new-profile-token")
    current = socketio.test_client(app, auth={"token": app_state.api_token})
    assert current.is_connected()
    current.get_received()

    finished = []

    def synthetic_bot(*, state, config, db, emit_func):
        emit_func("feed_event", {"type": "SYNTHETIC_PROGRESS"})
        finished.append(True)

    monkeypatch.setattr(app_state, "bot_thread", None)
    monkeypatch.setattr(bot_routes, "load_config", lambda: object())
    monkeypatch.setattr(bot_routes, "check_ai_available", lambda: False)
    monkeypatch.setattr("bot.bot.run_bot", synthetic_bot)
    try:
        assert bot_routes._scheduler_start_bot() == "started"
        app_state.bot_thread.join(timeout=5)
        assert finished == [True]
        assert not old.is_connected()
        assert current.is_connected()
        assert {
            event["name"] for event in current.get_received()
        } >= {"feed_event", "bot_status"}
    finally:
        for client in (old, current):
            if client.is_connected():
                client.disconnect()
