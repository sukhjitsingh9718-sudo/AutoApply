"""Cloud consent gates exercised without contacting an external provider."""

from unittest.mock import Mock

import pytest
from flask import Flask

from config.settings import AppConfig, load_config, save_config
from core.ai_engine import invoke_llm
from routes.config import config_bp


@pytest.fixture
def settings_client(monkeypatch, mock_data_dir, valid_app_config_data):
    monkeypatch.setattr("config.settings._keyring_available", False)
    monkeypatch.setattr("app_state.api_token", "synthetic-token")
    application = Flask(__name__)
    application.register_blueprint(config_bp)
    save_config(AppConfig(**valid_app_config_data, llm={"provider": "openai", "api_key": "synthetic-key"}))
    return application.test_client()


def update(client, **data):
    return client.put(
        "/api/config", json={"llm": data}, headers={"Authorization": "Bearer synthetic-token"}
    )


def test_saved_key_does_not_authorize_disclosure(settings_client, monkeypatch):
    provider = Mock()
    monkeypatch.setattr("core.ai_engine._call_openai_compatible", provider)
    with pytest.raises(RuntimeError, match="requires permission"):
        invoke_llm("Synthetic CV", load_config().llm)
    provider.assert_not_called()
    response = settings_client.put("/api/config", json={"llm": {"cloud_consent_provider": "openai"}})
    assert response.status_code == 401
    assert load_config().llm.cloud_consent_id == ""


def test_revoke_invalidates_queued_grant_even_after_opt_in(settings_client, monkeypatch):
    provider = Mock(return_value="Synthetic result")
    monkeypatch.setattr("core.ai_engine._call_openai_compatible", provider)
    assert update(settings_client, cloud_consent_provider="openai").status_code == 200
    queued = load_config()
    queued_llm = queued.llm
    assert invoke_llm("Synthetic CV", queued_llm) == "Synthetic result"
    assert update(settings_client, cloud_consent_provider="").status_code == 200
    save_config(queued)
    assert load_config().llm.cloud_consent_id == ""
    assert update(settings_client, cloud_consent_provider="openai").status_code == 200
    with pytest.raises(RuntimeError, match="permission changed"):
        invoke_llm("Synthetic CV", queued_llm)
    provider.assert_called_once()


def test_revocation_during_backoff_blocks_next_attempt(settings_client, monkeypatch):
    provider = Mock(side_effect=RuntimeError("(503)"))
    monkeypatch.setattr("core.ai_engine._call_openai_compatible", provider)
    assert update(settings_client, cloud_consent_provider="openai").status_code == 200
    queued = load_config().llm

    def revoke(_delay):
        assert update(settings_client, cloud_consent_provider="").status_code == 200

    monkeypatch.setattr("core.ai_engine.time.sleep", revoke)
    with pytest.raises(RuntimeError, match="permission changed"):
        invoke_llm("Synthetic CV", queued)
    provider.assert_called_once()


def test_provider_switch_clears_credentials_model_and_consent(settings_client):
    assert update(settings_client, model="old-model", cloud_consent_provider="openai").status_code == 200
    assert update(settings_client, provider="deepseek", api_key="synthetic-key", model="old-model",
                  cloud_consent_provider="deepseek").status_code == 200
    assert load_config().llm.provider == "deepseek"
    assert load_config().llm.api_key == ""
    assert load_config().llm.model == ""
    assert load_config().llm.cloud_consent_id == ""
    assert update(settings_client, api_key="new-key", cloud_consent_provider="deepseek").status_code == 200
    assert load_config().llm.cloud_consent_provider == "deepseek"


def test_legacy_global_vault_key_cannot_be_used(settings_client, monkeypatch):
    import sys

    keyring = Mock()
    keyring.get_password.return_value = "legacy-global-key"
    monkeypatch.setitem(sys.modules, "keyring", keyring)
    monkeypatch.setattr("config.settings._keyring_available", True)
    from config.settings import get_data_dir

    path = get_data_dir() / "config.json"
    contents = path.read_text(encoding="utf-8").replace("synthetic-key", "")
    path.write_text(contents, encoding="utf-8")
    assert load_config().llm.api_key == ""
    assert update(settings_client, cloud_consent_provider="openai").status_code == 200
    assert load_config().llm.cloud_consent_id == ""
    keyring.get_password.assert_not_called()


def test_local_resume_remains_available_without_cloud_consent(settings_client, monkeypatch, tmp_path):
    from bot.bot import _generate_docs

    config = load_config()
    fallback = tmp_path / "synthetic.pdf"
    fallback.write_bytes(b"synthetic local resume")
    config.profile.fallback_resume_path = str(fallback)
    generation = Mock()
    monkeypatch.setattr("core.ai_engine.generate_documents", generation)
    resume, _, _, meta = _generate_docs(Mock(), config, tmp_path)
    assert resume == fallback
    assert meta["reuse_source"] == "static_fallback"
    generation.assert_not_called()


def test_config_read_and_write_protect_internal_grant_and_credential(settings_client):
    assert update(settings_client, cloud_consent_provider="openai", cloud_consent_id="forged").status_code == 200
    grant_id = load_config().llm.cloud_consent_id
    assert grant_id and grant_id != "forged"
    config_response = settings_client.get("/api/config").get_json()
    assert config_response["llm"]["api_key"] == ""
    assert "cloud_consent_id" not in config_response["llm"]
    assert "keyring_key_id" not in config_response["llm"]
    assert update(settings_client, model="new-model", cloud_consent_id=grant_id).status_code == 200
    assert not load_config().llm.cloud_consent_id


def test_revoke_does_not_wait_for_admitted_transport(settings_client, monkeypatch):
    from concurrent.futures import ThreadPoolExecutor
    from threading import Event

    entered = Event()
    released = Event()

    def transport(*_args):
        entered.set()
        if not released.wait(timeout=5):
            raise AssertionError("revoking permission blocked behind active transport")
        return "synthetic result"

    monkeypatch.setattr("core.ai_engine._call_openai_compatible", transport)
    assert update(settings_client, cloud_consent_provider="openai").status_code == 200
    queued = load_config().llm
    with ThreadPoolExecutor(max_workers=2) as workers:
        in_flight = workers.submit(invoke_llm, "Synthetic CV", queued)
        assert entered.wait(timeout=5)
        try:
            revocation = workers.submit(update, settings_client, cloud_consent_provider="")
            assert revocation.result(timeout=3).status_code == 200
            with pytest.raises(RuntimeError, match="permission changed"):
                invoke_llm("Queued CV", queued)
        finally:
            released.set()
        assert in_flight.result(timeout=3) == "synthetic result"


def test_first_config_rejects_unauthenticated_llm_changes(
    settings_client, mock_data_dir, valid_app_config_data
):
    config_path = mock_data_dir / "config.json"
    config_path.unlink()
    data = dict(valid_app_config_data, llm={
        "provider": "openai", "api_key": "synthetic-key", "cloud_consent_provider": "openai",
    })
    assert settings_client.put("/api/config", json=data).status_code == 401
    assert not config_path.exists()
    response = settings_client.put(
        "/api/config", json=data, headers={"Authorization": "Bearer synthetic-token"}
    )
    assert response.status_code == 200
    assert load_config().llm.cloud_consent_provider == "openai"

def test_durable_revocation_is_visible_to_another_worker(settings_client, mock_data_dir):
    import subprocess
    import sys
    import time
    from pathlib import Path

    child = r"""
import sys
from pathlib import Path
from unittest.mock import patch

from config.settings import load_config
from core.ai_engine import invoke_llm

with patch("config.settings.get_data_dir", return_value=Path(sys.argv[1])), patch(
    "config.settings._keyring_available", False
), patch("requests.sessions.Session.request", side_effect=AssertionError("Unexpected network")) as transport:
    snapshot = load_config().llm
    assert snapshot.cloud_consent_id
    Path(sys.argv[1], "worker-ready").touch()
    assert sys.stdin.readline().strip() == "dispatch"
    try:
        invoke_llm("Synthetic queued CV", snapshot)
    except RuntimeError as failure:
        assert "permission changed" in str(failure)
    else:
        raise AssertionError("Revoked grant was accepted")
    transport.assert_not_called()
"""
    assert update(settings_client, cloud_consent_provider="openai").status_code == 200
    with subprocess.Popen(
        [sys.executable, "-c", child, str(mock_data_dir)],
        cwd=Path(__file__).resolve().parents[1],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    ) as worker:
        try:
            ready = mock_data_dir / "worker-ready"
            deadline = time.monotonic() + 30
            while not ready.exists() and worker.poll() is None and time.monotonic() < deadline:
                time.sleep(0.02)
            assert ready.exists(), "Synthetic worker did not read the saved grant"
            assert update(settings_client, cloud_consent_provider="").status_code == 200
            assert update(settings_client, cloud_consent_provider="openai").status_code == 200
            _, errors = worker.communicate("dispatch\n", timeout=30)
            assert worker.returncode == 0, errors
        finally:
            if worker.poll() is None:
                worker.kill()
