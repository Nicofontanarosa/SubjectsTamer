import sqlite3

from flask import Blueprint, current_app, jsonify, request

from common.game import error_response
from common.storage import connect
from routes.helpers import database_error_response, owned_ids, saved_team

team_bp = Blueprint("team", __name__)

# Updates the player's team with the specified cards.
# The request must contain a JSON array with three distinct card IDs.
# Verifies that every card exists in the catalog and in the player's collection.
@team_bp.put("/players/<player_id>/team")
def update_team(player_id):
    body = request.get_json(silent=True)
    monster_ids = body.get("monsterIds") if isinstance(body, dict) else None
    if (
        not isinstance(monster_ids, list)
        or len(monster_ids) != 3
        or any(not isinstance(monster_id, str) for monster_id in monster_ids)
        or len(set(monster_ids)) != 3
    ):
        return error_response("invalid_team", "A team must contain exactly three distinct cards", 400)
    if any(monster_id not in current_app.config["MONSTERS"] for monster_id in monster_ids):
        return error_response("unknown_card", "Every team card must be in the catalog", 400)
    try:
        with connect("collection.sqlite") as db:
            # Serialize ownership validation with compensation deletes.
            db.execute("BEGIN IMMEDIATE")
            owned = set(owned_ids(db, player_id))
            if not set(monster_ids).issubset(owned):
                return error_response("not_owned", "Your team can only use cards in your collection", 400)
            db.execute(
                """INSERT INTO teams(player_id, slot_1, slot_2, slot_3) VALUES (?, ?, ?, ?)
                   ON CONFLICT(player_id) DO UPDATE SET
                   slot_1 = excluded.slot_1, slot_2 = excluded.slot_2, slot_3 = excluded.slot_3""",
                (player_id, *monster_ids),
            )
    except sqlite3.Error:
        return database_error_response("updating a player's team")
    return jsonify({"playerId": player_id, "team": monster_ids}), 200

# Returns the player's saved team if it is valid.
# A valid team must contain exactly three distinct cards, all owned by the player.
@team_bp.get("/internal/players/<player_id>/team")
def get_validated_team(player_id):
    try:
        with connect("collection.sqlite") as db:
            db.execute("BEGIN IMMEDIATE")
            ids = owned_ids(db, player_id)
            team_ids = saved_team(db, player_id)
    except sqlite3.Error:
        return database_error_response("loading a player's team")
    if team_ids is None or len(team_ids) != 3 or len(set(team_ids)) != 3:
        return error_response("team_unavailable", "A valid three-card team is required", 400)
    monsters = current_app.config["MONSTERS"]
    if any(monster_id not in monsters for monster_id in team_ids):
        return error_response("team_invalid", "The saved team contains a card not in the catalog", 400)
    if not set(team_ids).issubset(set(ids)):
        return error_response("team_invalid", "The saved team contains a card not owned by the player", 400)
    return jsonify(
        {
            "playerId": player_id,
            "team": [monsters[monster_id] for monster_id in team_ids],
            "ownedIds": ids,
        }
    ), 200
