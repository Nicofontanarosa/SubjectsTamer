import json
import sqlite3
from datetime import datetime, timezone

from flask import Blueprint, current_app, jsonify, request

from common.game import error_response
from common.storage import connect

from common.secure import is_clean_text

# Blueprint containing all routes related to encounter history.
encounters_bp = Blueprint("encounters", __name__)

# Converts an ISO 8601 timestamp with a timezone into a datetime object.
# Returns None if the provided value is invalid or does not include a timezone.
def parse_timestamp(value):
    # Check that the input is a valid string before attempting to parse it.
    if not isinstance(value, str) or not is_clean_text(value, max_length=64):
        return None
    try:
        # Convert the ISO 8601 string into a Python datetime object.
        # The replacement allows timestamps ending in "Z" to be parsed correctly.
        if value.endswith("Z"):
            value = value[:-1] + "+00:00"

        timestamp = datetime.fromisoformat(value)

        # A timezone is mandatory to avoid ambiguous timestamps.
        if timestamp.tzinfo is None or timestamp.utcoffset() is None:
            return None

        return timestamp
    except ValueError:
        # Return None if the timestamp cannot be parsed.
        return None

# Builds the JSON representation of an encounter using a database row.
# Monster IDs stored in the database are replaced with their full catalog data.
def encounter_payload(row):
    monsters = current_app.config["MONSTERS"]
    team_ids = json.loads(row["team_json"])
    return {
        "battleId": row["battle_id"],
        "boss": dict(monsters[row["boss_id"]]),
        "teamUsed": [dict(monsters[monster_id]) for monster_id in team_ids],
        "result": row["result"],
        "outcome": row["outcome"],
        "turns": row["turns"],
        "startedAt": row["started_at"],
        "completedAt": row["completed_at"],
    }

# POST /internal/encounters
# Records the result of a completed encounter in the database.
@encounters_bp.post("/internal/encounters")
def record_encounter():
    body = request.get_json(silent=True)

    if not isinstance(body, dict):
        return error_response("invalid_request", "A JSON object is required", 400)

    # Extract the encounter information from the request body.
    battle_id = body.get("battleId")
    player_id = body.get("playerId")
    boss_id = body.get("bossId")
    team_ids = body.get("teamUsed")
    result = body.get("result")
    outcome = body.get("outcome", result)
    turns = body.get("turns")
    completed_at = body.get("timestamp")
    started_at = body.get("startedAt", completed_at)

    # Validate the battle identifier.
    if not is_clean_text(battle_id, max_length=80) or not battle_id:
        return error_response("invalid_battle", "A battle identifier is required", 400)

    # Validate the player identifier.
    if not is_clean_text(player_id, max_length=128) or not player_id:
        return error_response("invalid_player", "A player identifier is required", 400)

    # Retrieve the available monster catalog.
    monsters = current_app.config["MONSTERS"]

    # Check that the boss exists in the monster catalog.
    if not isinstance(boss_id, str) or boss_id not in monsters:
        return error_response("invalid_boss", "The boss must belong to the card catalog", 400)

    # Validate the player's team
    if (
        not isinstance(team_ids, list)
        or len(team_ids) != 3
        or any(not isinstance(monster_id, str) or monster_id not in monsters for monster_id in team_ids)
        or len(set(team_ids)) != 3
    ):
        return error_response("invalid_team", "History requires three distinct catalog cards", 400)

    # Validate the encounter result.
    if not isinstance(result, str) or result not in ("win", "loss"):
        return error_response("invalid_result", "Result must be win or loss", 400)

    if not isinstance(outcome, str) or not is_clean_text(outcome, max_length=40):
        return error_response("invalid_outcome", "Invalid encounter outcome", 400)

    # Validate the number of turns.
    if not isinstance(turns, int) or isinstance(turns, bool) or not 0 <= turns <= 100_000:
        return error_response("invalid_turns", "Turn count must be a non-negative integer", 400)

    # Parse both timestamps and ensure they include timezone information.
    completed = parse_timestamp(completed_at)
    started = parse_timestamp(started_at)

    if completed is None or started is None:
        return error_response("invalid_timestamp", "Valid start and completion timestamps are required", 400)

    # Ensure that the encounter start time is not later than its completion time.
    if started > completed:
        return error_response("invalid_timestamp", "The start timestamp cannot be after the completion timestamp", 400)

    # Normalize both timestamps to UTC and serialize them as ISO 8601 Z timestamps.
    started_at = started.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")
    completed_at = completed.astimezone(timezone.utc).isoformat().replace("+00:00", "Z")

    # Serialize the team IDs into compact JSON for database storage.
    encoded_team = json.dumps(team_ids, separators=(",", ":"))

    try:
        with connect("encounters.sqlite") as db:

            # Check whether an encounter with this battle ID already exists.
            existing = db.execute(
                "SELECT * FROM encounters WHERE battle_id = ?", (battle_id,)
            ).fetchone()

            # An existing battle ID can only be reused if all submitted data match.
            if existing:
                same_encounter = (
                    existing["player_id"] == player_id
                    and existing["boss_id"] == boss_id
                    and existing["team_json"] == encoded_team
                    and existing["result"] == result
                    and existing["outcome"] == outcome
                    and existing["turns"] == turns
                    and existing["started_at"] == started_at
                    and existing["completed_at"] == completed_at
                )

                # Return a conflict if the same battle ID refers to different data.
                if not same_encounter:
                    return error_response("battle_id_conflict", "This battle ID belongs to another result", 409)

                # Return the existing encounter without inserting a duplicate row.
                return jsonify({"encounter": encounter_payload(existing), "duplicate": True}), 200

            # Insert the new encounter into the database.
            db.execute(
                """INSERT INTO encounters
                (battle_id, player_id, boss_id, team_json, result, outcome, turns, started_at, completed_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    battle_id,
                    player_id,
                    boss_id,
                    encoded_team,
                    result,
                    outcome,
                    turns,
                    started_at,
                    completed_at,
                ),
            )

            # Retrieve the newly inserted row to build the response payload.
            row = db.execute(
                "SELECT * FROM encounters WHERE battle_id = ?", (battle_id,)
            ).fetchone()

        # Return the newly recorded encounter.
        return jsonify({"encounter": encounter_payload(row), "duplicate": False}), 201

    except sqlite3.Error:
        current_app.logger.exception("Failed to record encounter battle_id=%s", battle_id)
    return error_response("database_error", "Unable to record the encounter", 500)

# GET /players/<player_id>/encounters
# Retrieves a player's encounter history using pagination.
@encounters_bp.get("/players/<player_id>/encounters")
def get_encounters(player_id):
    if not is_clean_text(player_id, max_length=128) or not player_id:
        return error_response("invalid_player", "A valid player identifier is required", 400)
    
    # Read and validate pagination parameters from the query string.
    try:
        # Reject requests containing multiple values for the same parameter.
        if len(request.args.getlist("limit")) > 1 or len(request.args.getlist("offset")) > 1:
            raise ValueError()

        # Use default pagination values when parameters are not provided.
        limit = int(request.args.get("limit", "20"))
        offset = int(request.args.get("offset", "0"))

    except ValueError:
        # Reject pagination parameters that cannot be converted to integers.
        return error_response("invalid_pagination", "Limit and offset must be integers", 400)

    # Ensure the page size and offset are within the accepted ranges.
    if not 1 <= limit <= 100 or not 0 <= offset <= (1 << 63) - 1:
        return error_response("invalid_pagination", "Limit must be 1-100 and offset cannot be negative", 400)

    try:
        # Open the encounters database connection.
        with connect("encounters.sqlite") as db:

            # Count all encounters belonging to the player.
            total = db.execute(
                "SELECT COUNT(*) AS count FROM encounters WHERE player_id = ?", (player_id,)
            ).fetchone()["count"]

            # Retrieve the requested page of encounters.
            rows = db.execute(
                """SELECT * FROM encounters WHERE player_id = ?
                ORDER BY completed_at DESC, battle_id DESC LIMIT ? OFFSET ?""",
                (player_id, limit, offset),
            ).fetchall()

        return jsonify(
            {
                "encounters": [encounter_payload(row) for row in rows],
                "pagination": {"limit": limit, "offset": offset, "total": total},
            }
        ), 200

    except sqlite3.Error:
        current_app.logger.exception("Failed to retrieve encounters for player_id=%s", player_id)
    return error_response("database_error", "Unable to retrieve player encounters", 500)

# DELETE /internal/players/<player_id>/encounters
# Deletes all encounter history records belonging to the specified player.
@encounters_bp.delete("/internal/players/<player_id>/encounters")
def delete_encounters(player_id):
    # Validate the player identifier before accessing the database.
    if not isinstance(player_id, str) or not is_clean_text(player_id, max_length=128) or not player_id:
        return error_response("invalid_player", "A valid player identifier is required", 400)

    try:
        # Open the encounters database connection and delete all records for this player.
        with connect("encounters.sqlite") as db:
            cursor = db.execute(
                "DELETE FROM encounters WHERE player_id = ?",
                (player_id,)
            )

            deleted_count = cursor.rowcount

        current_app.logger.info(
            "Deleted %s encounters for player_id=%s",
            deleted_count,
            player_id
        )

    except sqlite3.Error:
        current_app.logger.exception(
            "Failed to delete encounters for player_id=%s",
            player_id
        )
        return error_response("database_error", "Unable to delete player encounters", 500)
    return "", 204

# DELETE /internal/players/<player_id>/encounters/<battle_id>
# Deletes a specific encounter belonging to a player.
@encounters_bp.delete("/internal/players/<player_id>/encounters/<battle_id>")
def delete_encounter(player_id, battle_id):
    # Validate the player identifier.
    if not is_clean_text(player_id, max_length=128) or not player_id:
        return error_response("invalid_player", "A player identifier is required", 400)

    # Validate the battle identifier.
    if not is_clean_text(battle_id, max_length=80) or not battle_id:
        return error_response("invalid_battle", "A valid battle identifier is required", 400)

    try:
        # Both identifiers are used to ensure the encounter belongs to the given player.
        with connect("encounters.sqlite") as db:
            db.execute(
                "DELETE FROM encounters WHERE player_id = ? AND battle_id = ?",
                (player_id, battle_id),
            )

    except sqlite3.Error:
        current_app.logger.exception(
            "Failed to compensate encounter battle_id=%s player_id=%s",
            battle_id,
            player_id,
        )
        return error_response("database_error", "Unable to remove the encounter", 500)
    return "", 204
