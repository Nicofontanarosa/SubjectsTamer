"""Registrazione applicativa e inizializzazione della collezione."""

import logging
from datetime import datetime, timezone

import requests

if __package__ == "component":
    from database import Database
else:
    from ..database import Database

from .exceptions import ConflictError, DependencyError, StorageError, ValidationError
from .lifecycle import account_lock, auth_request
from .player_profile import finish_rollback
from .services import COLLECTOR_URL, internal_request

logger = logging.getLogger(__name__)


def register_player(body):
    player_id = body.get("playerId")
    with account_lock(player_id):
        state = auth_request("GET", player_id)
        if state == "rolling_back":
            finish_rollback(player_id)
            raise ConflictError("registration_cancelled", "Previous registration was cancelled. Retry registration.")
        if state not in ("pending", "active"):
            raise ConflictError("account_state", "Account cannot be registered in its current state")
        try:
            with Database() as db:
                row = db.fetch_one("SELECT * FROM players WHERE player_id = ?", (player_id,))
            if state == "active":
                if row is None:
                    raise ConflictError("account_state", "Active account has no profile")
                return dict(row), False
            created = row is None
            if created:
                nickname = body.get("nickname")
                avatar = body.get("avatar", "ranger")
                bio = body.get("bio", "")
                if not isinstance(nickname, str) or not nickname.strip() or len(nickname.strip()) > 32:
                    raise ValidationError("invalid_nickname", "Nickname must contain 1 to 32 characters")
                if not isinstance(avatar, str) or len(avatar) > 40 or not isinstance(bio, str) or len(bio) > 500:
                    raise ValidationError("invalid_profile", "Avatar or biography is too long")
                profile = (nickname.strip(), avatar, bio.strip())
                try:
                    for value in profile:
                        value.encode("utf-8")
                except UnicodeError as exc:
                    raise ValidationError("invalid_profile", "Profile details are invalid") from exc
                with Database() as db:
                    db.execute("""INSERT INTO players (player_id, nickname, avatar, bio, created_at)
                                  VALUES (?, ?, ?, ?, ?)""",
                               (player_id, *profile, datetime.now(timezone.utc).isoformat()))
                    row = db.fetch_one("SELECT * FROM players WHERE player_id = ?", (player_id,))
        except ValidationError:
            # rifiuto definitivo locale: annulliamo il tentativo prima di liberare l'email.
            finish_rollback(player_id)
            raise
        except Database.IntegrityError as exc:
            if "UNIQUE constraint failed" in str(exc):
                finish_rollback(player_id)
                raise ConflictError("account_exists", "Nickname is already in use") from exc
            raise StorageError("storage_error", "The account could not be created") from exc
        except Database.Error as exc:
            logger.exception("Could not create player account")
            raise StorageError("storage_error", "The account could not be created") from exc

        # il profilo pending è persistente ma inaccessibile all'utente. Non teniamo
        # una transazione sqlite aperta durante la chiamata; il retry usa lo stesso id.
        try:
            response = internal_request("collector", "POST",
                f"{COLLECTOR_URL}/internal/players/{player_id}/collection/initialize")
        except requests.RequestException as exc:
            raise DependencyError("service_unavailable", "The collection service is unavailable") from exc
        if response.status_code not in (200, 201):
            raise DependencyError("initialization_failed", "The starting collection could not be created")
        auth_request("POST", player_id, "activate")
        return dict(row), created
