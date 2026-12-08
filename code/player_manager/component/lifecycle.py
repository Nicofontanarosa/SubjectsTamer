"""Coordinamento delle operazioni sullo stesso giocatore tra i worker Gunicorn."""

import fcntl
import hashlib
import os
import time
from contextlib import contextmanager
from pathlib import Path

import requests

from .exceptions import ConflictError, DependencyError, NotFoundError, StorageError, ValidationError
from .services import AUTHENTICATOR_URL, internal_request


def validate_id(player_id):
    # UUID in produzione; i seed dei component test usano id test-player-*.
    if not isinstance(player_id, str) or not player_id or len(player_id) > 128 or not all(
        ch.isascii() and (ch.isalnum() or ch in "-_") for ch in player_id
    ):
        raise ValidationError("invalid_player_id", "Player ID is invalid")


@contextmanager
def account_lock(player_id):
    validate_id(player_id)
    directory = Path(os.getenv("DATA_DIR", "/data")) / "account-locks"
    try:
        directory.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise StorageError("storage_error", "Account coordination unavailable") from exc
    # 256 lock persistenti sul volume locale; un crash libera il lock del processo.
    stripe = hashlib.sha256(player_id.encode()).hexdigest()[:2]
    with (directory / stripe).open("a") as lock:
        deadline = time.monotonic() + 2
        while True:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                break
            except BlockingIOError:
                if time.monotonic() >= deadline:
                    raise ConflictError("operation_in_progress", "Retry the account operation shortly")
                time.sleep(0.05)
        try:
            yield
        finally:
            fcntl.flock(lock, fcntl.LOCK_UN)


def auth_request(method, player_id, operation=""):
    path = f"/internal/credentials/{player_id}"
    if operation:
        path += "/" + operation
    try:
        response = internal_request("authenticator", method, AUTHENTICATOR_URL + path)
    except requests.RequestException as exc:
        raise DependencyError("auth_unavailable", "Account service is unavailable") from exc
    if response.status_code == 404:
        raise NotFoundError("not_found", "Account not found")
    if response.status_code == 409:
        raise ConflictError("account_state", "Account is not in the required state")
    if response.status_code != (200 if method == "GET" else 204):
        raise DependencyError("auth_unavailable", "Account service did not confirm the operation")
    if method == "GET":
        try:
            state = response.json()["account_status"]
            if state not in ("pending", "active", "deleting", "rolling_back"):
                raise ValueError()
            return state
        except (ValueError, KeyError, TypeError) as exc:
            raise DependencyError("auth_unavailable", "Invalid account service response") from exc
