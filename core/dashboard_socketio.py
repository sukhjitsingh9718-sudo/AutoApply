"""Credential-scoped delivery of dashboard progress events."""

from __future__ import annotations

import hashlib
import secrets
import threading
from collections.abc import Callable

from flask import Flask
from flask_socketio import SocketIO


def _fingerprint(token: str) -> bytes:
    return hashlib.sha256(token.encode("utf-8")).digest()


class DashboardSocketIO(SocketIO):
    """Track the authorizing credential for each dashboard connection."""

    def __init__(self, app: Flask, current_token: Callable[[], str], **options):
        super().__init__(app, **options)
        self._current_token = current_token
        self._dashboard_clients: dict[str, bytes] = {}
        self._dashboard_lock = threading.Lock()

    def authorize_dashboard(self, sid: str, token: object) -> bool:
        if not isinstance(token, str) or not token.isascii():
            return False
        with self._dashboard_lock:
            expected = self._current_token()
            if not expected or not expected.isascii() or not secrets.compare_digest(token, expected):
                return False
            self._dashboard_clients[sid] = _fingerprint(expected)
            return True

    def forget_dashboard(self, sid: str) -> None:
        with self._dashboard_lock:
            self._dashboard_clients.pop(sid, None)

    def publish_dashboard(self, event: str, data: dict) -> None:
        """Fence background events against a credential change before enqueueing."""
        with self._dashboard_lock:
            expected = _fingerprint(self._current_token())
            revoked = [
                sid for sid, fingerprint in self._dashboard_clients.items() if fingerprint != expected
            ]
            for sid in revoked:
                self._dashboard_clients.pop(sid)
            for sid in self._dashboard_clients:
                self.emit(event, data, to=sid)

        # Disconnect handlers re-enter the registry, so run them outside its lock.
        for sid in revoked:
            self.server.disconnect(sid, namespace="/")
