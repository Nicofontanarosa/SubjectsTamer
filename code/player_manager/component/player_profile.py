"""Logica di lettura, modifica e cancellazione dei profili dei giocatori."""

import logging

import requests

if __package__ == "component":
    from database import Database
else:
    from ..database import Database

from .exceptions import ConflictError, DependencyError, NotFoundError, StorageError, ValidationError
from .lifecycle import account_lock, auth_request
from .services import COLLECTOR_URL, ENCOUNTER_URL, GAME_MANAGER_URL, internal_request

logger = logging.getLogger(__name__)


# il parametro player_id è già stato estratto dall'URL da app.py.
def get_player(player_id):
    try:
        with Database() as db:
            row = db.fetch_one("SELECT * FROM players WHERE player_id = ?", (player_id,))
    except Database.Error as exc:
        raise StorageError("storage_error", "The profile could not be read") from exc
    if row is None:
        raise NotFoundError("not_found", "Player not found")
    # restituiamo un dizionario; la scelta dei campi da mostrare spetta ad app.py.
    return dict(row)


# aggiorna i tre campi del profilo e recupera i dati aggiornati.
def update_player(player_id, body):
    nickname = body.get("nickname")
    avatar = body.get("avatar")
    bio = body.get("bio")

    # la PUT richiede tutti e tre i campi, anche se un valore non cambia.
    if (
        not isinstance(nickname, str)
        or not nickname.strip()
        or len(nickname.strip()) > 32
        or not isinstance(avatar, str)
        or len(avatar) > 40
        or not isinstance(bio, str)
        or len(bio) > 500
    ):
        raise ValidationError("invalid_profile", "Profile details are invalid")

    try:
        for value in (nickname, avatar, bio):
            value.encode("utf-8")
    except UnicodeError as exc:
        raise ValidationError("invalid_profile", "Profile details are invalid") from exc

    # update e select usano la stessa transazione: commit solo quando entrambe riescono.
    try:
        with Database() as db:
            db.execute(
                "UPDATE players SET nickname = ?, avatar = ?, bio = ? WHERE player_id = ?",
                (nickname.strip(), avatar, bio.strip(), player_id),
            )
            row = db.fetch_one("SELECT * FROM players WHERE player_id = ?", (player_id,))
    except Database.IntegrityError as exc:
        if "UNIQUE constraint failed" in str(exc):
            raise ConflictError("nickname_taken", "That nickname is already in use") from exc
        logger.exception("Could not update player profile")
        raise StorageError("storage_error", "The profile could not be saved") from exc
    except Database.Error as exc:
        logger.exception("Could not update player profile")
        raise StorageError("storage_error", "The profile could not be saved") from exc

    if row is None:
        raise NotFoundError("not_found", "Player not found")
    return dict(row)


# per eliminare un player vanno rimossi anche i suoi dati negli altri microservizi.
def delete_player(player_id):
    with account_lock(player_id):
        # blocchiamo le normali richieste prima di rimuovere i dati applicativi.
        try:
            auth_request("POST", player_id, "begin-deletion")
        except NotFoundError:
            # il gateway ha già autenticato il retry: se l'identità è stata rimossa,
            # ripetere la pulizia è ancora sicuro (gli id non vengono riutilizzati).
            pass
        cleanup_player(player_id)
        auth_request("DELETE", player_id)


def abort_registration(player_id):
    # operazione amministrativa esplicita, non una compensazione cieca dopo timeout.
    with account_lock(player_id):
        finish_rollback(player_id)


def finish_rollback(player_id):
    # chiamata con il lock dell'account già acquisito.
    auth_request("POST", player_id, "begin-rollback")
    cleanup_player(player_id)
    auth_request("DELETE", player_id)


def cleanup_player(player_id):
    failures = []
    for target, service_url, path in (
        ("game_manager", GAME_MANAGER_URL, f"/internal/players/{player_id}/battles"),
        ("encounter", ENCOUNTER_URL, f"/internal/players/{player_id}/encounters"),
        ("collector", COLLECTOR_URL, f"/internal/players/{player_id}/collection"),
    ):
        try:
            # i DELETE vengono inviati direttamente ai servizi, non al nostro database.
            response = internal_request(target, "DELETE", f"{service_url}{path}")
            # anche 404 è accettato: significa che lì i dati erano già assenti.
            if response.status_code not in (200, 204, 404):
                logger.error("Account cleanup failed for %s: %s", service_url, response.status_code)
                failures.append(service_url)
        except requests.RequestException:
            # un timeout non ci dice con certezza se la cancellazione sia avvenuta.
            logger.exception("Account cleanup request failed for %s", service_url)
            failures.append(service_url)

    if failures:
        # se almeno un servizio fallisce, non eliminiamo il player locale.
        # il client può riprovare la DELETE; i servizi già puliti accettano anche il 404.
        raise DependencyError(
            "cleanup_incomplete",
            "Some game data could not be removed. Retry account deletion to finish cleanup.",
        )

    # tutti i servizi hanno confermato: ora possiamo eliminare il player locale.
    try:
        with Database() as db:
            db.execute("DELETE FROM players WHERE player_id = ?", (player_id,))
    except Database.Error as exc:
        raise StorageError("storage_error", "The profile could not be removed") from exc
    # non prepariamo la risposta http: app.py restituirà 204 senza contenuto.
