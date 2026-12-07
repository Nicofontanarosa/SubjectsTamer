import random
import sqlite3

from flask import Blueprint, current_app, jsonify, request

from common.game import error_response
from common.storage import connect
from routes.helpers import database_error_response, owned_ids, saved_team

collection_bp = Blueprint("collection", __name__)

# Returns the player's collection of monsters, their saved team, and progress information.
@collection_bp.get("/players/<player_id>/collection")
def get_collection(player_id):
    try:
        with connect("collection.sqlite") as db:
            ids = owned_ids(db, player_id)
            team_ids = saved_team(db, player_id)
    except sqlite3.Error:
        return database_error_response("loading a player's collection")
    return jsonify(
        {
            "monsters": [current_app.config["MONSTERS"][monster_id] for monster_id in ids],
            "team": team_ids or [],
            "progress": {"owned": len(ids), "total": len(current_app.config["CATALOG"])},
        }
    ), 200

# Initializes the player's collection with three random cards from the catalog that have a CFU of 6 or 9.
# If the player already has a collection, it returns the existing collection without making any changes.
# Called by the Player Manager when a new player is created. 
@collection_bp.post("/internal/players/<player_id>/collection/initialize")
def initialize_collection(player_id):
    catalog = current_app.config["CATALOG"]
    candidates = [monster for monster in catalog if monster["cfu"] in (6, 9)]
    if len(candidates) < 3:
        return error_response("catalog_invalid", "At least three 6 or 9 CFU cards are required", 500)
    chosen = random.sample(candidates, 3)
    try:
        with connect("collection.sqlite") as db:
            existing = db.execute(
                "SELECT monster_id FROM collection WHERE player_id = ?", (player_id,)
            ).fetchall()
            if existing:
                return jsonify({"playerId": player_id, "monsterIds": [row["monster_id"] for row in existing]}), 200
            db.executemany(
                "INSERT INTO collection(player_id, monster_id) VALUES (?, ?)",
                [(player_id, monster["id"]) for monster in chosen],
            )
            db.execute(
                "INSERT INTO teams(player_id, slot_1, slot_2, slot_3) VALUES (?, ?, ?, ?)",
                (player_id, *(monster["id"] for monster in chosen)),
            )
    except sqlite3.Error:
        return database_error_response("initializing a player's collection")
    return jsonify({"playerId": player_id, "monsterIds": [monster["id"] for monster in chosen]}), 201

# Adds a new monster to the player's collection if it is valid and not already owned.
@collection_bp.post("/internal/players/<player_id>/collection/monsters")
def add_monster(player_id):
    monster_id = request.get_json(silent=True)
    monster_id = monster_id.get("monsterId") if isinstance(monster_id, dict) else None
    monsters = current_app.config["MONSTERS"]
    if not isinstance(monster_id, str) or monster_id not in monsters:
        return error_response("unknown_card", "A valid catalog card is required", 400)
    try:
        with connect("collection.sqlite") as db:
            collection_count = db.execute(
                "SELECT COUNT(*) AS count FROM collection WHERE player_id = ?",
                (player_id,),
            ).fetchone()["count"]
            if collection_count == 0:
                return error_response("invalid_player", "No collection exists for this player ID", 400)
            db.execute(
                "INSERT OR IGNORE INTO collection(player_id, monster_id) VALUES (?, ?)",
                (player_id, monster_id),
            )
            ids = owned_ids(db, player_id)
    except sqlite3.Error:
        return database_error_response("adding a monster to a player's collection")
    return jsonify({"playerId": player_id, "monster": monsters[monster_id], "owned": len(ids)}), 200

# Removes one captured card when Game Manager compensates a cancelled victory.
@collection_bp.delete("/internal/players/<player_id>/collection/monsters/<monster_id>")
def remove_monster(player_id, monster_id):
    if not player_id or monster_id not in current_app.config["MONSTERS"]:
        return error_response("invalid_card", "A valid player and catalog card are required", 400)
    try:
        with connect("collection.sqlite") as db:
            # Keep replacement and removal atomic with concurrent team updates.
            db.execute("BEGIN IMMEDIATE")
            team = db.execute(
                "SELECT slot_1, slot_2, slot_3 FROM teams WHERE player_id = ?",
                (player_id,),
            ).fetchone()
            if team is not None:
                team_slots = [team["slot_1"], team["slot_2"], team["slot_3"]]
                replaced_slots = [
                    index for index, team_monster_id in enumerate(team_slots)
                    if team_monster_id == monster_id
                ]
                if replaced_slots:
                    assigned_ids = set(team_slots)
                    replacements = [
                        owned_monster_id
                        for owned_monster_id in owned_ids(db, player_id)
                        if owned_monster_id != monster_id
                        and owned_monster_id not in assigned_ids
                    ]
                    if len(replacements) < len(replaced_slots):
                        # Do not leave a saved team pointing at an unowned card.
                        db.execute("DELETE FROM teams WHERE player_id = ?", (player_id,))
                    else:
                        slot_columns = ("slot_1", "slot_2", "slot_3")
                        for slot_index, replacement_id in zip(replaced_slots, replacements):
                            db.execute(
                                f"UPDATE teams SET {slot_columns[slot_index]} = ? "  # nosec B608
                                "WHERE player_id = ?",
                                (replacement_id, player_id),
                            )
                            assigned_ids.add(replacement_id)
            db.execute(
                "DELETE FROM collection WHERE player_id = ? AND monster_id = ?",
                (player_id, monster_id),
            )
    except sqlite3.Error:
        return database_error_response("compensating a captured card")
    return "", 204

# Deletes the player's collection and team from the database.
@collection_bp.delete("/internal/players/<player_id>/collection")
def delete_collection(player_id):
    try:
        with connect("collection.sqlite") as db:
            db.execute("DELETE FROM teams WHERE player_id = ?", (player_id,))
            db.execute("DELETE FROM collection WHERE player_id = ?", (player_id,))
    except sqlite3.Error:
        return database_error_response("deleting a player's collection")
    return "", 204
