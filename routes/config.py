"""Configuration, setup status, and AI provider routes.

Implements: FR-009 (configuration API), FR-010 (setup status), FR-074 (AI provider validation).
"""

from __future__ import annotations

import logging
from hmac import compare_digest
from pathlib import Path
from uuid import uuid4

from flask import Blueprint, jsonify, request
from pydantic import ValidationError

import app_state
from config.settings import (
    CLOUD_PROVIDERS,
    AppConfig,
    cloud_dispatch_lock,
    get_data_dir,
    is_first_run,
    load_config,
    save_config,
)
from core.ai_engine import validate_api_key as _validate_api_key
from core.i18n import t
from routes.bot import check_ai_available

logger = logging.getLogger(__name__)

config_bp = Blueprint("config", __name__)


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

@config_bp.route("/api/config", methods=["GET"])
def get_config():
    config = load_config()
    if config is None:
        return jsonify({})
    result = config.model_dump()
    llm = result["llm"]
    llm["api_key"] = ""
    llm.pop("cloud_consent_id")
    llm.pop("keyring_key_id")
    return jsonify(result)


@config_bp.route("/api/config", methods=["PUT"])
def update_config():
    data = request.get_json()
    if not isinstance(data, dict):
        return jsonify({"error": t("errors.request_body_json")}), 400
    if "llm" in data:
        token = app_state.api_token
        supplied = request.headers.get("Authorization", "")
        if not token or not compare_digest(supplied.encode(), f"Bearer {token}".encode()):
            return jsonify({"error": t("errors.unauthorized")}), 401

    with cloud_dispatch_lock:
        try:
            existing = load_config()
            merged = existing.model_dump() if existing else {}
            for key, value in data.items():
                if key in merged and isinstance(merged[key], dict) and isinstance(value, dict):
                    merged[key].update(value)
                else:
                    merged[key] = value.copy() if isinstance(value, dict) else value
            if "llm" in data and isinstance(data["llm"], dict):
                llm = merged["llm"]
                old = existing.llm if existing else None
                provider_changed = old is not None and llm.get("provider") != old.provider
                if provider_changed:
                    # Select and save the provider before entering its credentials.
                    llm.update(api_key="", model="")
                llm["keyring_key_id"] = (
                    old.keyring_key_id
                    if old and not provider_changed and llm.get("api_key") == old.api_key
                    else ""
                )
                llm["cloud_consent_id"] = ""
                llm["cloud_consent_provider"] = ""
                consent = data["llm"].get("cloud_consent_provider")
                same_request_settings = bool(
                    old and not provider_changed and llm.get("api_key") == old.api_key
                    and llm.get("model") == old.model
                )
                if (
                    not provider_changed
                    and isinstance(consent, str)
                    and consent in CLOUD_PROVIDERS
                    and consent == llm.get("provider")
                    and llm.get("api_key")
                ):
                    llm["cloud_consent_provider"] = consent
                    if old and same_request_settings and old.cloud_consent_provider == consent:
                        llm["cloud_consent_id"] = old.cloud_consent_id or uuid4().hex
                    else:
                        llm["cloud_consent_id"] = uuid4().hex
                elif old and same_request_settings and "cloud_consent_provider" not in data["llm"]:
                    llm["cloud_consent_provider"] = old.cloud_consent_provider
                    llm["cloud_consent_id"] = old.cloud_consent_id
            config = AppConfig(**merged)
        except ValidationError as e:
            return jsonify({"error": t("errors.invalid_config", count=e.error_count())}), 400
        save_config(config, update_llm="llm" in data)
    return jsonify({
        "success": True,
        "cloud_consent_provider": config.llm.cloud_consent_provider,
        "cloud_model": config.llm.model,
    })


# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------

@config_bp.route("/api/setup/status", methods=["GET"])
def setup_status():
    return jsonify({
        "is_first_run": is_first_run(),
        "ai_available": check_ai_available(),
    })


# ---------------------------------------------------------------------------
# AI Provider
# ---------------------------------------------------------------------------

@config_bp.route("/api/ai/validate", methods=["POST"])
def validate_ai_key():
    data = request.get_json(force=True) or {}
    provider = data.get("provider", "")
    api_key = data.get("api_key", "")
    model = data.get("model", "")
    if not provider or not api_key:
        return jsonify({"error": t("errors.provider_key_required")}), 400
    if provider not in ("anthropic", "openai", "google", "deepseek"):
        return jsonify({"error": t("errors.unsupported_provider", provider=provider)}), 400
    valid = _validate_api_key(provider, api_key, model or None)
    return jsonify({"valid": valid})


# ---------------------------------------------------------------------------
# Default Resume
# ---------------------------------------------------------------------------

_ALLOWED_RESUME_EXT = {".pdf", ".docx"}
_MAX_RESUME_SIZE = 5 * 1024 * 1024  # 5 MB


@config_bp.route("/api/config/default-resume", methods=["POST"])
def upload_default_resume():
    """Upload a default resume file (PDF or DOCX, max 5 MB)."""
    f = request.files.get("file")
    if not f or not f.filename:
        return jsonify({"error": "No file provided"}), 400

    ext = Path(f.filename).suffix.lower()
    if ext not in _ALLOWED_RESUME_EXT:
        return jsonify({"error": f"Unsupported format. Allowed: {', '.join(_ALLOWED_RESUME_EXT)}"}), 400

    data = f.read()
    if len(data) > _MAX_RESUME_SIZE:
        return jsonify({"error": "File too large (max 5 MB)"}), 400

    dest = get_data_dir() / f"default_resume{ext}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_bytes(data)

    # Save path in config
    config = load_config()
    if config:
        config.profile.fallback_resume_path = str(dest)
        save_config(config)

    logger.info("Default resume saved: %s", dest)
    return jsonify({"success": True, "filename": f.filename, "path": str(dest)})


@config_bp.route("/api/config/default-resume", methods=["GET"])
def get_default_resume():
    """Get current default resume info."""
    config = load_config()
    path = config.profile.fallback_resume_path if config else None
    if path and Path(path).exists():
        return jsonify({"filename": Path(path).name, "path": path})
    return jsonify({"filename": None, "path": None})


@config_bp.route("/api/config/default-resume", methods=["DELETE"])
def delete_default_resume():
    """Remove the default resume."""
    config = load_config()
    if config and config.profile.fallback_resume_path:
        p = Path(config.profile.fallback_resume_path)
        if p.exists():
            p.unlink()
        config.profile.fallback_resume_path = None
        save_config(config)
    return jsonify({"success": True})
