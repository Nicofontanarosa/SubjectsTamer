# Moduli standard per log, configurazione, casualita', concorrenza e identificativi.
import logging
import copy
import json
import os
import random
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timedelta, timezone

import requests
from flask import Flask, jsonify, request

from common.game import (
    error_response,
    load_catalog,
)
from common.storage import connect
from common.secure import harden, is_clean_text


#########################     Var       ######################################

# Inizializza il servizio Flask e imposta il livello dei log.
from common.service_auth import protect, headers as service_headers

app = Flask(__name__)
harden(app)
protect(app, "game_manager")
LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()
logging.basicConfig(
    level=getattr(logging, LOG_LEVEL, logging.INFO),
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
app.logger.setLevel(getattr(logging, LOG_LEVEL, logging.INFO))

# Indirizzi dei servizi esterni e durata massima di inattivita' di una battaglia.
COLLECTOR_URL = os.environ.get("COLLECTOR_URL", "https://collector:5005").rstrip("/")
ENCOUNTER_URL = os.environ.get("ENCOUNTER_URL", "https://encounter:5005").rstrip("/")
CA_BUNDLE = os.environ.get("CA_BUNDLE", "/run/secrets/ca")
BATTLE_TTL_MINUTES = int(os.environ.get("BATTLE_TTL_MINUTES", "30"))

# Carica il catalogo dei mostri e prepara gli archivi in memoria delle battaglie.
CATALOG, MONSTERS = load_catalog()
BATTLES = {}
PLAYER_BATTLES = {}
BATTLE_LOCK = threading.RLock()
STARTING_PLAYERS = set()
IN_FLIGHT_FINALIZATIONS = set()
FINALIZATION_LOCK = threading.Lock()
HTTP_TIMEOUT_SECONDS = max(0.1, float(os.environ.get("SERVICE_HTTP_TIMEOUT_SECONDS", "5")))
RECONCILIATION_INTERVAL_SECONDS = max(
    1.0, float(os.environ.get("RECONCILIATION_INTERVAL_SECONDS", "300"))
)
MAX_DIAGNOSTIC_BODY_LENGTH = 2000
MAX_STORED_DIAGNOSTICS_PER_BATTLE = 50
TEMPORARY_SYNC_MESSAGE = (
    "Si è verificato un problema temporaneo di sincronizzazione. "
    "Riprova più tardi; non potrai avviare un'altra partita finché la sincronizzazione non sarà completata."
)
CANCELLED_BATTLE_MESSAGE = (
    "Si è verificato un errore: la partita è stata annullata e non conteggiata. "
    "Puoi avviare una nuova partita."
)
CANCELLED_PARTIAL_BATTLE_MESSAGE = (
    "Si è verificato un errore e la partita è stata annullata. "
    "Puoi avviare una nuova partita; una parte del risultato potrebbe essere già stata registrata."
)
COMPLETED_BATTLES_TABLE = "completed_battles"



############################       Func      #######################################
def error_response_wrapper(error, message, status):
    # Crea una risposta d'errore nel formato comune usato dagli altri servizi.
    return error_response(error, message, status)


def player_id_from_request(body):
    # Estrae playerId (solo se il corpo e' un dizionario e il valore e' una stringa non vuota).
    player_id = body.get("playerId") if isinstance(body, dict) else None
    return player_id if is_clean_text(player_id, max_length=128) and player_id else None


def initialize_database():
    """Create the Game Manager's private database for completed battles only."""
    try:
        with connect("game_manager.sqlite") as db:
            db.executescript(
                f"""
                CREATE TABLE IF NOT EXISTS {COMPLETED_BATTLES_TABLE} (
                    battle_id TEXT PRIMARY KEY,
                    player_id TEXT NOT NULL,
                    boss_id TEXT NOT NULL,
                    team_json TEXT NOT NULL,
                    result TEXT NOT NULL CHECK(result IN ('win', 'loss')),
                    outcome TEXT NOT NULL,
                    turns INTEGER NOT NULL,
                    started_at TEXT NOT NULL,
                    completed_at TEXT NOT NULL,
                    collector_status TEXT NOT NULL,
                    encounter_status TEXT NOT NULL,
                    finalized INTEGER NOT NULL DEFAULT 0,
                    terminal_status TEXT NOT NULL DEFAULT 'pending',
                    compensation_status TEXT NOT NULL DEFAULT 'not_required',
                    collector_compensation_status TEXT NOT NULL DEFAULT 'not_required',
                    encounter_compensation_status TEXT NOT NULL DEFAULT 'not_required',
                    diagnostics_json TEXT NOT NULL DEFAULT '[]',
                    updated_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS completed_battles_pending
                    ON {COMPLETED_BATTLES_TABLE}(finalized, player_id);
                """
            )
            existing_columns = {
                row["name"]
                for row in db.execute(
                    f"PRAGMA table_info({COMPLETED_BATTLES_TABLE})"
                ).fetchall()
            }
            for column in (
                "collector_compensation_status",
                "encounter_compensation_status",
            ):
                if column not in existing_columns:
                    db.execute(
                        f"ALTER TABLE {COMPLETED_BATTLES_TABLE} "
                        f"ADD COLUMN {column} TEXT NOT NULL DEFAULT 'not_required'"
                    )
    except sqlite3.Error:
        app.logger.exception("event=game_manager_database_initialization_failed")
        raise


def completed_battle_record(battle):
    """Build the minimal durable payload needed by Collector and Encounter."""
    return {
        "battle_id": battle["battleId"],
        "player_id": battle["playerId"],
        "boss_id": battle["boss"]["id"],
        "team_json": json.dumps(
            [member["id"] for member in battle["team"]], separators=(",", ":")
        ),
        "result": battle["result"],
        "outcome": battle["outcome"],
        "turns": battle["turns"],
        "started_at": battle["startedAt"],
        "completed_at": battle["completedAt"],
        "collector_status": "pending" if battle["result"] == "win" else "skipped",
        "encounter_status": "pending",
        "updated_at": datetime.now(timezone.utc).isoformat(),
    }


def save_completed_battle(record):
    """Persist a result before making any calls to downstream services."""
    with connect("game_manager.sqlite") as db:
        db.execute(
            f"""
            INSERT OR IGNORE INTO {COMPLETED_BATTLES_TABLE}
                (battle_id, player_id, boss_id, team_json, result, outcome, turns,
                 started_at, completed_at, collector_status, encounter_status, updated_at)
            VALUES
                (:battle_id, :player_id, :boss_id, :team_json, :result, :outcome, :turns,
                 :started_at, :completed_at, :collector_status, :encounter_status, :updated_at)
            """,
            record,
        )


def delete_completed_battles(player_id):
    """Remove every persisted completed battle belonging to a player."""
    with connect("game_manager.sqlite") as db:
        db.execute(
            f"DELETE FROM {COMPLETED_BATTLES_TABLE} WHERE player_id = ?",  # nosec B608
            (player_id,),
        )


def get_pending_battles(player_id=None):
    """Return non-finalized durable results in stable order for recovery."""
    with connect("game_manager.sqlite") as db:
        if player_id is None:
            rows = db.execute(
                f"SELECT battle_id FROM {COMPLETED_BATTLES_TABLE} "  # nosec B608
                "WHERE finalized = 0 ORDER BY completed_at, battle_id"
            ).fetchall()
        else:
            rows = db.execute(
                f"SELECT battle_id FROM {COMPLETED_BATTLES_TABLE} "  # nosec B608
                "WHERE finalized = 0 AND player_id = ? ORDER BY completed_at, battle_id",
                (player_id,),
            ).fetchall()
    return [row["battle_id"] for row in rows]


def get_completed_battle(battle_id):
    with connect("game_manager.sqlite") as db:
        row = db.execute(
            f"SELECT * FROM {COMPLETED_BATTLES_TABLE} WHERE battle_id = ?",  # nosec B608
            (battle_id,),
        ).fetchone()
    return dict(row) if row else None


def update_propagation_status(battle_id, service, status, diagnostic=None):
    """Commit one service's independent propagation result."""
    status_column = f"{service}_status"
    if status_column not in ("collector_status", "encounter_status"):
        raise ValueError(f"Unknown propagation service: {service}")
    with connect("game_manager.sqlite") as db:
        if diagnostic:
            row = db.execute(
                f"SELECT diagnostics_json FROM {COMPLETED_BATTLES_TABLE} WHERE battle_id = ?",  # nosec B608
                (battle_id,),
            ).fetchone()
            diagnostics = json.loads(row["diagnostics_json"]) if row else []
            diagnostics = (diagnostics + [diagnostic])[-MAX_STORED_DIAGNOSTICS_PER_BATTLE:]
            db.execute(
                f"UPDATE {COMPLETED_BATTLES_TABLE} SET {status_column} = ?, "  # nosec B608
                "diagnostics_json = ?, updated_at = ? WHERE battle_id = ?",
                (status, json.dumps(diagnostics), datetime.now(timezone.utc).isoformat(), battle_id),
            )
        else:
            db.execute(
                f"UPDATE {COMPLETED_BATTLES_TABLE} SET {status_column} = ?, "  # nosec B608
                "updated_at = ? WHERE battle_id = ?",
                (status, datetime.now(timezone.utc).isoformat(), battle_id),
            )


def update_compensation_status(battle_id, service, status, diagnostic=None):
    """Persist the actual response from a service's compensating DELETE."""
    status_column = f"{service}_compensation_status"
    if status_column not in (
        "collector_compensation_status",
        "encounter_compensation_status",
    ):
        raise ValueError(f"Unknown compensation service: {service}")
    with connect("game_manager.sqlite") as db:
        if diagnostic:
            row = db.execute(
                f"SELECT diagnostics_json FROM {COMPLETED_BATTLES_TABLE} WHERE battle_id = ?",  # nosec B608
                (battle_id,),
            ).fetchone()
            diagnostics = json.loads(row["diagnostics_json"]) if row else []
            diagnostics = (diagnostics + [diagnostic])[-MAX_STORED_DIAGNOSTICS_PER_BATTLE:]
            db.execute(
                f"UPDATE {COMPLETED_BATTLES_TABLE} SET {status_column} = ?, "  # nosec B608
                "diagnostics_json = ?, updated_at = ? WHERE battle_id = ?",
                (
                    status,
                    json.dumps(diagnostics),
                    datetime.now(timezone.utc).isoformat(),
                    battle_id,
                ),
            )
        else:
            db.execute(
                f"UPDATE {COMPLETED_BATTLES_TABLE} SET {status_column} = ?, "  # nosec B608
                "updated_at = ? WHERE battle_id = ?",
                (status, datetime.now(timezone.utc).isoformat(), battle_id),
            )


def set_terminal_battle_status(battle_id, terminal_status, compensation_status):
    with connect("game_manager.sqlite") as db:
        db.execute(
            f"UPDATE {COMPLETED_BATTLES_TABLE} SET finalized = 1, "  # nosec B608
            "terminal_status = ?, compensation_status = ?, updated_at = ? "
            "WHERE battle_id = ?",
            (
                terminal_status,
                compensation_status,
                datetime.now(timezone.utc).isoformat(),
                battle_id,
            ),
        )


def set_compensation_overall_status(battle_id, status):
    with connect("game_manager.sqlite") as db:
        db.execute(
            f"UPDATE {COMPLETED_BATTLES_TABLE} SET compensation_status = ?, "  # nosec B608
            "updated_at = ? WHERE battle_id = ?",
            (status, datetime.now(timezone.utc).isoformat(), battle_id),
        )


def claim_finalization(battle_id):
    """Prevent close, recovery, and player reconciliation from processing one ID together."""
    with FINALIZATION_LOCK:
        if battle_id in IN_FLIGHT_FINALIZATIONS:
            return False
        IN_FLIGHT_FINALIZATIONS.add(battle_id)
        return True


def release_finalization(battle_id):
    with FINALIZATION_LOCK:
        IN_FLIGHT_FINALIZATIONS.discard(battle_id)


def log_downstream_failure(
    *,
    battle_id,
    player_id,
    service,
    endpoint,
    method,
    status_code,
    payload,
    response_body,
    attempt,
    detail,
):
    app.logger.error(
        "event=downstream_http_failure battle_id=%s player_id=%s service=%s "
        "endpoint=%s method=%s status_code=%s attempt=%s payload=%s "
        "response_body=%s detail=%s",
        battle_id,
        player_id,
        service,
        endpoint,
        method,
        status_code,
        attempt,
        json.dumps(payload, ensure_ascii=False, sort_keys=True),
        response_body[:MAX_DIAGNOSTIC_BODY_LENGTH],
        detail,
    )


def alive_monster_in_team(battle):
    # Restituisce i membri della squadra con punti vita ancora maggiori di zero.
    return [member for member in battle["team"] if member["currentHp"] > 0]


def type_matchup_calculation(attacker_department, defender_department):
    # Imposta i moltiplicatori neutri; alcuni dipartimenti hanno vantaggio sugli altri.
    attack_multiplier = 1.0
    defense_multiplier = 1.0
    if attacker_department == "Computer Science" and defender_department == "Engineering":
        attack_multiplier = 1.2
        defense_multiplier = 0.8
    elif attacker_department == "Engineering" and defender_department == "Medicine and Surgery":
        attack_multiplier = 1.2
        defense_multiplier = 0.8
    elif attacker_department == "Medicine and Surgery" and defender_department == "Law":
        attack_multiplier = 1.2
        defense_multiplier = 0.8
    elif attacker_department == "Law" and defender_department == "Computer Science":
        attack_multiplier = 1.2
        defense_multiplier = 0.8
    return attack_multiplier, defense_multiplier


def append_event(battle, text):
    # Aggiunge un evento al turno corrente e conserva solo gli ultimi 24 eventi.
    battle["events"].append({"turn": battle["turns"], "text": text})
    battle["events"] = battle["events"][-24:]
    battle["latestEvent"] = text


def strike(attacker, defender, *, is_boss):
    # Calcola i modificatori di attacco e difesa in base ai dipartimenti dei contendenti.
    attack_multiplier, defense_multiplier = type_matchup_calculation(
        attacker["department"], defender["department"]
    )

    # Usa le statistiche da battaglia del boss e quelle normali degli alleati.
    attack_stat = attacker["battleStats"]["attack"] if is_boss else attacker["stats"]["attack"]
    defense_stat = defender["battleStats"]["defense"] if "battleStats" in defender else defender["stats"]["defense"]
   
    # Applica intervalli di potenza e mitigazione diversi per boss e alleati.
    if is_boss:
        power = random.uniform(0.46, 0.62)
        mitigation = 0.25
    else:
        power = random.uniform(1.65, 1.95)
        mitigation = 0.38
    # Il danno non puo' scendere sotto 6; restituisce anche i flag di vantaggio/svantaggio.
    damage = max(6, round(attack_stat * power * attack_multiplier - defense_stat * mitigation * defense_multiplier))
    return damage, attack_multiplier > 1, defense_multiplier < 1


def public_battle(battle):
    # Seleziona i soli dati della battaglia da esporre nelle risposte dell'API.
    return {
        "battleId": battle["battleId"],
        "playerId": battle["playerId"],
        "boss": battle["boss"],
        "team": battle["team"],
        "initiative": battle["initiative"],
        "activeTurn": battle["activeTurn"],
        "turns": battle["turns"],
        "status": battle["status"],
        "result": battle["result"],
        "outcome": battle["outcome"],
        "reward": battle["reward"],
        "events": battle["events"],
        "latestEvent": battle["latestEvent"],
        "startedAt": battle["startedAt"],
        "completedAt": battle["completedAt"],
        "finalized": battle["finalized"],
    }


def cleanup_expired():
    # Calcola la soglia temporale oltre la quale una battaglia e' considerata inattiva.
    expiry = datetime.now(timezone.utc) - timedelta(minutes=BATTLE_TTL_MINUTES)
    # Protegge gli archivi condivisi mentre individua e rimuove le battaglie scadute.
    with BATTLE_LOCK:
        expired = [
            battle_id
            for battle_id, battle in BATTLES.items()
            if datetime.fromisoformat(battle["lastActivityTime"]) < expiry
        ]
        for battle_id in expired:
            battle = BATTLES.pop(battle_id)
            # Rimuove il collegamento al giocatore solo se punta ancora a questa battaglia.
            if PLAYER_BATTLES.get(battle["playerId"]) == battle_id:
                PLAYER_BATTLES.pop(battle["playerId"], None)


def boss_turn(battle):
    # Il boss sceglie casualmente un alleato ancora in piedi come bersaglio.
    targets = alive_monster_in_team(battle)
    
    if not targets:
        # Se non ci sono bersagli vivi, la battaglia termina con una sconfitta.
        battle["status"] = "lost"
        battle["result"] = "loss"
        battle["outcome"] = "defeat"
        return
    
    target = random.choice(targets)
    # Calcola e applica il danno, senza permettere ai punti vita di scendere sotto zero.
    damage, advantaged, weakened = strike(battle["boss"], target, is_boss=True)
    target["currentHp"] = max(0, target["currentHp"] - damage)
    battle["turns"] += 1

    # Descrive l'attacco e aggiunge dettagli sul vantaggio e sull'eventuale KO.
    detail = f"{battle['boss']['name']} struck {target['name']} for {damage} damage"
    if advantaged:
        detail += " with a department advantage"
    if target["currentHp"] == 0:
        detail += "; the ally was knocked out"
    append_event(battle, detail + ".")

    # Se l'attacco ha messo KO tutta la squadra, registra la sconfitta.
    if not alive_monster_in_team(battle):
        battle["status"] = "lost"
        battle["result"] = "loss"
        battle["outcome"] = "defeat"


def call_downstream_once(
    *,
    battle_id,
    player_id,
    service,
    endpoint,
    payload=None,
    method="POST",
    success_statuses=(200, 201),
):
    """Make one request for this reconciliation cycle; the worker schedules future retries."""
    method = method.upper()
    request_function = getattr(requests, method.lower(), None)
    if request_function is None:
        raise ValueError(f"Unsupported downstream HTTP method: {method}")

    try:
        request_options = {
            "timeout": HTTP_TIMEOUT_SECONDS,
            "verify": CA_BUNDLE,
            "headers": service_headers("game_manager", "collector" if endpoint.startswith(COLLECTOR_URL + "/") else "encounter"),
            "allow_redirects": False,
        }
        if payload is not None:
            request_options["json"] = payload
        response = request_function(endpoint, **request_options)
    except requests.RequestException as exc:
        transient_detail = f"{type(exc).__name__}: {exc}"
        app.logger.warning(
            "event=downstream_retry_scheduled battle_id=%s player_id=%s service=%s "
            "endpoint=%s method=%s status_code=network_error attempt=1 "
            "timeout_seconds=%s next_retry_seconds=%s payload=%s detail=%s",
            battle_id,
            player_id,
            service,
            endpoint,
            method,
            HTTP_TIMEOUT_SECONDS,
            RECONCILIATION_INTERVAL_SECONDS,
            json.dumps(payload, ensure_ascii=False, sort_keys=True),
            transient_detail,
        )
        return {
            "status": "pending",
            "diagnostic": {
                "service": service,
                "kind": "network_error",
                "detail": transient_detail,
                "attempts": 1,
                "nextRetrySeconds": RECONCILIATION_INTERVAL_SECONDS,
            },
        }

    if response.status_code in success_statuses:
        app.logger.info(
            "event=downstream_operation_succeeded battle_id=%s player_id=%s "
            "service=%s endpoint=%s method=%s status_code=%s",
            battle_id,
            player_id,
            service,
            endpoint,
            method,
            response.status_code,
        )
        return {"status": "succeeded", "diagnostic": None}

    response_body = response.text[:MAX_DIAGNOSTIC_BODY_LENGTH]
    if 500 <= response.status_code <= 599:
        detail = (
            f"transient server error; next retry scheduled in "
            f"{RECONCILIATION_INTERVAL_SECONDS:g} seconds"
        )
        log_downstream_failure(
            battle_id=battle_id,
            player_id=player_id,
            service=service,
            endpoint=endpoint,
            method=method,
            status_code=response.status_code,
            payload=payload,
            response_body=response_body,
            attempt=1,
            detail=detail,
        )
        return {
            "status": "pending",
            "diagnostic": {
                "service": service,
                "kind": "http_5xx",
                "status_code": response.status_code,
                "response": response_body,
                "attempts": 1,
                "nextRetrySeconds": RECONCILIATION_INTERVAL_SECONDS,
            },
        }

    detail = (
        "deterministic client/contract or validation error"
        if 300 <= response.status_code <= 499
        else "unexpected non-success HTTP response"
    )
    log_downstream_failure(
        battle_id=battle_id,
        player_id=player_id,
        service=service,
        endpoint=endpoint,
        method=method,
        status_code=response.status_code,
        payload=payload,
        response_body=response_body,
        attempt=1,
        detail=detail,
    )
    return {
        "status": "failed_4xx",
        "diagnostic": {
            "service": service,
            "kind": "permanent_http_error",
            "status_code": response.status_code,
            "response": response_body,
            "detail": detail,
        },
    }


def mark_completed_record_terminal(battle_id):
    """Compensate confirmed side effects before closing a permanently failed battle."""
    record = get_completed_battle(battle_id)
    if record is None:
        raise RuntimeError(f"Completed battle {battle_id} was not persisted")

    permanent_failure = (
        record["collector_status"] == "failed_4xx"
        or record["encounter_status"] == "failed_4xx"
    )
    if permanent_failure:
        # A timed-out/5xx propagation may still have committed remotely. Retry it
        # until its outcome is known before deleting a result that may not exist yet.
        if record["collector_status"] == "pending" or record["encounter_status"] == "pending":
            set_compensation_overall_status(battle_id, "pending")
            return "pending"

        compensations = {
            "collector": {
                "propagation_status": record["collector_status"],
                "compensation_status": record["collector_compensation_status"],
                "endpoint": (
                    f"{COLLECTOR_URL}/internal/players/{record['player_id']}"
                    f"/collection/monsters/{record['boss_id']}"
                ),
            },
            "encounter": {
                "propagation_status": record["encounter_status"],
                "compensation_status": record["encounter_compensation_status"],
                "endpoint": (
                    f"{ENCOUNTER_URL}/internal/players/{record['player_id']}"
                    f"/encounters/{record['battle_id']}"
                ),
            },
        }
        successful_services = []
        for service, operation in compensations.items():
            if operation["propagation_status"] != "succeeded":
                continue
            successful_services.append(service)
            if operation["compensation_status"] == "not_required":
                update_compensation_status(battle_id, service, "pending")
                operation["compensation_status"] = "pending"
            if operation["compensation_status"] != "pending":
                continue

            compensation_result = call_downstream_once(
                battle_id=battle_id,
                player_id=record["player_id"],
                service=f"{service}_compensation",
                endpoint=operation["endpoint"],
                method="DELETE",
                success_statuses=(200, 204),
            )
            update_compensation_status(
                battle_id,
                service,
                compensation_result["status"],
                compensation_result["diagnostic"],
            )
            operation["compensation_status"] = compensation_result["status"]
            app.logger.info(
                "event=compensation_operation_result battle_id=%s player_id=%s "
                "service=%s endpoint=%s method=DELETE result=%s",
                battle_id,
                record["player_id"],
                service,
                operation["endpoint"],
                compensation_result["status"],
            )

        refreshed_record = get_completed_battle(battle_id)
        compensation_statuses = [
            refreshed_record["collector_compensation_status"],
            refreshed_record["encounter_compensation_status"],
        ]
        if "pending" in compensation_statuses:
            set_compensation_overall_status(battle_id, "pending")
            return "pending"

        compensation_succeeded = all(
            refreshed_record[f"{service}_compensation_status"] == "succeeded"
            for service in successful_services
        )
        overall_compensation_status = (
            "compensated" if successful_services and compensation_succeeded
            else "failed" if successful_services
            else "not_required"
        )
        set_terminal_battle_status(
            battle_id, "cancelled", overall_compensation_status
        )
        app.logger.log(
            logging.INFO if compensation_succeeded else logging.ERROR,
            "event=battle_cancellation_completed battle_id=%s player_id=%s "
            "compensation_status=%s compensated_services=%s",
            battle_id,
            record["player_id"],
            overall_compensation_status,
            ",".join(successful_services) if successful_services else "none",
        )
        return "cancelled" if compensation_succeeded else "cancelled_partial"

    if record["collector_status"] in ("succeeded", "skipped") and record[
        "encounter_status"
    ] == "succeeded":
        with connect("game_manager.sqlite") as db:
            db.execute(
                f"UPDATE {COMPLETED_BATTLES_TABLE} SET finalized = 1, "  # nosec B608
                "terminal_status = 'succeeded', updated_at = ? WHERE battle_id = ?",
                (datetime.now(timezone.utc).isoformat(), battle_id),
            )
        return "succeeded"
    return "pending"


def reconcile_battle_record(battle_id):
    """Advance each independently tracked downstream status without holding BATTLE_LOCK."""
    record = get_completed_battle(battle_id)
    if record is None or record["finalized"]:
        return record["terminal_status"] if record else "missing"

    collector_payload = {"monsterId": record["boss_id"]}
    collector_endpoint = f"{COLLECTOR_URL}/internal/players/{record['player_id']}/collection/monsters"
    encounter_payload = {
        "battleId": record["battle_id"],
        "playerId": record["player_id"],
        "bossId": record["boss_id"],
        "teamUsed": json.loads(record["team_json"]),
        "result": record["result"],
        "outcome": record["outcome"],
        "turns": record["turns"],
        "timestamp": record["completed_at"],
        "startedAt": record["started_at"],
    }

    # Alternate the first call by battle ID. This exercises and preserves either
    # order; each response is committed before the next request is made.
    service_order = ["collector", "encounter"]
    if int(record["battle_id"].replace("-", "")[-1], 16) % 2:
        service_order.reverse()

    for service in service_order:
        if service == "collector" and record["collector_status"] == "pending":
            result = call_downstream_once(
                battle_id=battle_id,
                player_id=record["player_id"],
                service="collector",
                endpoint=collector_endpoint,
                payload=collector_payload,
            )
            update_propagation_status(
                battle_id, "collector", result["status"], result["diagnostic"]
            )
            record["collector_status"] = result["status"]
        elif service == "encounter" and record["encounter_status"] == "pending":
            result = call_downstream_once(
                battle_id=battle_id,
                player_id=record["player_id"],
                service="encounter",
                endpoint=f"{ENCOUNTER_URL}/internal/encounters",
                payload=encounter_payload,
            )
            update_propagation_status(
                battle_id, "encounter", result["status"], result["diagnostic"]
            )
            record["encounter_status"] = result["status"]

    return mark_completed_record_terminal(battle_id)


def reconcile_battle(battle_id):
    """Claim a battle ID so request handling and background recovery cannot overlap."""
    if not claim_finalization(battle_id):
        return "in_flight"
    try:
        return reconcile_battle_record(battle_id)
    except sqlite3.Error:
        app.logger.exception(
            "event=game_manager_reconciliation_database_error battle_id=%s", battle_id
        )
        return "pending"
    finally:
        release_finalization(battle_id)


def reconcile_pending_battles_once():
    """Attempt each pending battle once, isolating failures to that record."""
    try:
        pending_battle_ids = get_pending_battles()
    except sqlite3.Error:
        app.logger.exception("event=game_manager_recovery_scan_failed")
        return

    for battle_id in pending_battle_ids:
        try:
            status = reconcile_battle(battle_id)
            if status == "pending":
                app.logger.info(
                    "event=battle_still_pending battle_id=%s next_retry_seconds=%s",
                    battle_id,
                    RECONCILIATION_INTERVAL_SECONDS,
                )
        except Exception:
            app.logger.exception(
                "event=battle_reconciliation_record_failed battle_id=%s",
                battle_id,
            )


def reconcile_pending_battles():
    """Retry pending records every configured interval without aborting the scan on one failure."""
    while True:
        try:
            reconcile_pending_battles_once()
        except Exception:
            app.logger.exception("event=game_manager_reconciliation_cycle_failed")
        time.sleep(RECONCILIATION_INTERVAL_SECONDS)


def finalization_error_response(status):
    if status == "cancelled":
        return error_response("battle_cancelled", CANCELLED_BATTLE_MESSAGE, 502)
    if status == "cancelled_partial":
        return error_response("battle_cancelled", CANCELLED_PARTIAL_BATTLE_MESSAGE, 502)
    return error_response("synchronization_pending", TEMPORARY_SYNC_MESSAGE, 503)


def remove_battle_from_memory(battle_id, player_id):
    """Remove only volatile active state once the completed record is durable."""
    with BATTLE_LOCK:
        BATTLES.pop(battle_id, None)
        if PLAYER_BATTLES.get(player_id) == battle_id:
            PLAYER_BATTLES.pop(player_id, None)


def finalize_battle(battle):
    """Persist a completed result, release volatile state, and reconcile both services."""
    if battle["completedAt"] is None:
        battle["completedAt"] = datetime.now(timezone.utc).isoformat()
    battle_id = battle["battleId"]
    if not claim_finalization(battle_id):
        return finalization_error_response("in_flight")

    saved = False
    try:
        save_completed_battle(completed_battle_record(battle))
        saved = True
        remove_battle_from_memory(battle_id, battle["playerId"])
        status = reconcile_battle_record(battle_id)
    except sqlite3.Error:
        app.logger.exception(
            "event=completed_battle_persistence_failed battle_id=%s player_id=%s",
            battle_id,
            battle["playerId"],
        )
        if not saved:
            with BATTLE_LOCK:
                active_battle = BATTLES.get(battle_id)
                if active_battle is not None:
                    active_battle["finalizing"] = False
        return finalization_error_response("pending")
    finally:
        release_finalization(battle_id)

    if status in ("cancelled", "cancelled_partial"):
        return finalization_error_response(status)
    if status != "succeeded":
        return finalization_error_response("pending")

    battle["finalized"] = True
    battle["activeTurn"] = "complete"
    for member in battle["team"]:
        member["currentHp"] = member["stats"]["hp"]
    if battle["result"] == "win":
        battle["reward"] = dict(MONSTERS[battle["boss"]["id"]])
        append_event(
            battle,
            f"{battle['boss']['name']} joined your collection. Your team is restored.",
        )
    elif battle["outcome"] == "abandoned":
        append_event(battle, "The encounter was abandoned. Your team is restored.")
    else:
        append_event(battle, "The encounter is over. Your team is restored.")
    return None


def make_boss(monster):
    # Copia le statistiche del mostro e le potenzia per adattarlo al ruolo di boss.
    boss = dict(monster)
    base_stats = boss["stats"]
    boss["normalStats"] = dict(base_stats)
    boss["battleStats"] = {
        key: max(1, round(value * 2.5)) for key, value in base_stats.items()
    }
    boss["stats"] = dict(boss["battleStats"])
    boss["isBoss"] = True
    boss["currentHp"] = boss["stats"]["hp"]
    return boss


def touch(battle):
    # Aggiorna il timestamp usato per calcolare la scadenza per inattivita'.
    battle["lastActivityTime"] = datetime.now(timezone.utc).isoformat()





############################      API      #######################################

@app.post("/battles") #ok
def start_battle():
    body = request.get_json(silent=True)
    player_id = player_id_from_request(body)
    if player_id is None:
        return error_response_wrapper("invalid_player", "A player ID is required to start a battle", 400)

    cleanup_expired()
    with BATTLE_LOCK:
        active_id = PLAYER_BATTLES.get(player_id)
        if active_id and active_id in BATTLES:
            battle = BATTLES[active_id]
            if battle.get("finalizing"):
                return finalization_error_response("in_flight")
            touch(battle)
            return jsonify(public_battle(battle)), 200
        if player_id in STARTING_PLAYERS:
            return finalization_error_response("in_flight")
        STARTING_PLAYERS.add(player_id)

    try:
        # A durable unfinished result blocks another battle until recovery succeeds.
        cancelled_result = None
        try:
            pending_battle_ids = get_pending_battles(player_id)
        except sqlite3.Error:
            app.logger.exception(
                "event=player_reconciliation_scan_failed player_id=%s", player_id
            )
            return finalization_error_response("pending")
        for pending_id in pending_battle_ids:
            propagation_status = reconcile_battle(pending_id)
            if propagation_status in ("cancelled", "cancelled_partial"):
                cancelled_result = propagation_status
            elif propagation_status != "succeeded":
                return finalization_error_response("pending")
        if cancelled_result:
            return finalization_error_response(cancelled_result)

        try:
            collector_response = requests.get(
                f"{COLLECTOR_URL}/internal/players/{player_id}/team",
                timeout=HTTP_TIMEOUT_SECONDS,
                verify=CA_BUNDLE,
                headers=service_headers("game_manager", "collector"),
                allow_redirects=False,
            )
        except requests.RequestException:
            app.logger.exception(
                "event=team_load_failed player_id=%s service=collector "
                "endpoint=%s method=GET timeout_seconds=%s",
                player_id,
                f"{COLLECTOR_URL}/internal/players/{player_id}/team",
                HTTP_TIMEOUT_SECONDS,
            )
            return error_response_wrapper("team_unavailable", "The active team could not be loaded", 502)
        if collector_response.status_code != 200:
            return error_response_wrapper("team_unavailable", "A valid three-card team is required", 409)

        try:
            monster_data = collector_response.json()
        except ValueError:
            app.logger.error("event=invalid_team_response player_id=%s service=collector", player_id)
            return error_response_wrapper("team_unavailable", "Collector returned an invalid response", 502)
        if (
            not isinstance(monster_data, dict)
            or not isinstance(monster_data.get("team"), list)
            or not isinstance(monster_data.get("ownedIds"), list)
        ):
            return error_response_wrapper("team_unavailable", "Collector returned an invalid response", 502)

        owned_ids = set(monster_data["ownedIds"])
        candidates = [monster for monster in CATALOG if monster["id"] not in owned_ids]
        if not candidates:
            return error_response_wrapper("graduated", "You have collected every available subject", 409)

        boss_source = random.choices(candidates, weights=[monster["cfu"] for monster in candidates], k=1)[0]
        team = [
            {**monster, "currentHp": monster["stats"]["hp"]}
            for monster in monster_data["team"]
        ]
        boss = make_boss(boss_source)
        battle_id = str(uuid.uuid4())
        started_at = datetime.now(timezone.utc).isoformat()
        initiative = random.choice(("player", "boss"))
        battle = {
            "battleId": battle_id,
            "playerId": player_id,
            "boss": boss,
            "team": team,
            "initiative": initiative,
            "activeTurn": initiative,
            "turns": 0,
            "status": "in_progress",
            "result": None,
            "outcome": None,
            "reward": None,
            "events": [],
            "latestEvent": (
                "The coin falls. You strike first."
                if initiative == "player"
                else "The coin falls. The boss strikes first."
            ),
            "startedAt": started_at,
            "completedAt": None,
            "lastActivityTime": started_at,
            "finalized": False,
            "finalizing": False,
        }
        battle["events"].append({"turn": 0, "text": battle["latestEvent"]})

        with BATTLE_LOCK:
            BATTLES[battle_id] = battle
            PLAYER_BATTLES[player_id] = battle_id
            if initiative == "boss":
                boss_turn(battle)
                if battle["status"] == "in_progress":
                    battle["activeTurn"] = "player"
            touch(battle)
            requires_finalization = battle["status"] != "in_progress"
            if requires_finalization:
                battle["finalizing"] = True
                battle_snapshot = copy.deepcopy(battle)

        if requires_finalization:
            failure = finalize_battle(battle_snapshot)
            if failure:
                return failure
            return jsonify(public_battle(battle_snapshot)), 201
        return jsonify(public_battle(battle)), 201
    finally:
        with BATTLE_LOCK:
            STARTING_PLAYERS.discard(player_id)


@app.post("/battles/<battle_id>/actions")
def play_action(battle_id):
    body = request.get_json(silent=True)
    if (
        not isinstance(body, dict)
        or body.get("actionType") not in ("attack", "abandon")
        or (
            body.get("actionType") == "attack"
            and not isinstance(body.get("moveId"), str)
        )
    ):
        return error_response_wrapper("invalid_action", "Use attack with a team card or abandon the encounter", 400)

    player_id = player_id_from_request(body)
    if player_id is None:
        return error_response_wrapper("invalid_player", "A player ID is required for this action", 400)

    cleanup_expired()
    battle_snapshot = None
    with BATTLE_LOCK:
        battle = BATTLES.get(battle_id)
        if battle is None:
            return error_response_wrapper("battle_not_found", "This encounter has expired or does not exist", 404)
        if battle["playerId"] != player_id:
            return error_response_wrapper("forbidden", "This encounter belongs to another player", 403)
        if battle.get("finalizing"):
            return finalization_error_response("in_flight")

        if body["actionType"] == "abandon":
            if battle["status"] == "in_progress":
                battle["status"] = "lost"
                battle["result"] = "loss"
                battle["outcome"] = "abandoned"
                battle["activeTurn"] = "complete"
                touch(battle)
                append_event(battle, "You withdrew from the encounter.")
        elif battle["status"] == "in_progress":
            if battle["activeTurn"] != "player":
                return error_response_wrapper("wrong_turn", "Wait for the boss turn to finish", 409)
            attacker = next(
                (
                    member
                    for member in battle["team"]
                    if member["id"] == body["moveId"] and member["currentHp"] > 0
                ),
                None,
            )
            if attacker is None:
                return error_response_wrapper("invalid_attacker", "Choose a living card from your active team", 400)

            damage, advantaged, weakened = strike(attacker, battle["boss"], is_boss=False)
            battle["boss"]["currentHp"] = max(0, battle["boss"]["currentHp"] - damage)
            battle["turns"] += 1
            detail = f"{attacker['name']} struck {battle['boss']['name']} for {damage} damage"
            if advantaged:
                detail += " with a department advantage"
            if weakened:
                detail += " through an exposed defense"
            append_event(battle, detail + ".")

            if battle["boss"]["currentHp"] == 0:
                battle["status"] = "won"
                battle["result"] = "win"
                battle["outcome"] = "victory"
            else:
                battle["activeTurn"] = "boss"
                boss_turn(battle)
                if battle["status"] == "in_progress":
                    battle["activeTurn"] = "player"
            touch(battle)

        if battle["status"] != "in_progress":
            battle["finalizing"] = True
            battle_snapshot = copy.deepcopy(battle)
        else:
            return jsonify(public_battle(battle)), 200

    failure = finalize_battle(battle_snapshot)
    if failure:
        return failure
    return jsonify(public_battle(battle_snapshot)), 200


@app.delete("/internal/players/<player_id>/battles")
def delete_player_battles(player_id):
    # Rimuove i risultati persistiti, le battaglie temporanee e il relativo indice.
    with BATTLE_LOCK:
        delete_completed_battles(player_id)
        battle_ids = [
            battle_id
            for battle_id, battle in BATTLES.items()
            if battle["playerId"] == player_id
        ]
        for battle_id in battle_ids:
            BATTLES.pop(battle_id, None)
        PLAYER_BATTLES.pop(player_id, None)
    return "", 204


@app.get("/health")
def health():
    # Rimuove prima gli incontri scaduti e poi restituisce lo stato del servizio.
    cleanup_expired()
    with BATTLE_LOCK:
        return jsonify(
            {
                "status": "ok",
                "service": "game-manager",
                "activeBattles": sum(not battle["finalized"] for battle in BATTLES.values()),
            }
        ), 200


initialize_database()
threading.Thread(
    target=reconcile_pending_battles,
    name="game-manager-reconciliation",
    daemon=True,
).start()