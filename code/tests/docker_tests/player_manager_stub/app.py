"""Stub HTTP per le dipendenze di Player Manager (Authenticator, Collector, Encounter, Game Manager).

Espone gli endpoint reali chiamati dal Player Manager e strumenti di controllo
/__reset, /__reset_all, /__configure e /__calls per i test Bruno.
"""

from collections import Counter
from threading import Lock
import time

from flask import Flask, jsonify, request

app = Flask(__name__)
lock = Lock()

DEFAULT_STATUSES = {
    "initialize": 201,
    "collector_delete": 204,
    "encounter_delete": 204,
    "game_manager_delete": 204,
    "activate": 204,
    "begin-deletion": 204,
    "begin-rollback": 204,
    "remove_identity": 204,
    "introspect": 200,
}

calls = []
rules = {}
# Stato iniziale degli account, utilizzato per il ripristino completo dello stub.
INITIAL_ACCOUNTS = {player_id: "active" for player_id in (
    "test-player-123", "test-player-secondary", "test-player-delete", "test-player-failed-delete",
)}
INITIAL_ACCOUNTS.update({player_id: "pending" for player_id in (
    "test-registration-success", "test-registration-failure", "test-registration-conflict", "test-registration-invalid",
    "test-registration-activation", "test-registration-rollback", "test-registration-timeout",
)})
accounts = INITIAL_ACCOUNTS.copy()
identity_calls = []
# Un unico ordine temporale per le chiamate ai servizi di gioco e di identità.
events = []


def reply(operation, player_id):
    with lock:
        rule = rules.get(operation, {})
        status = rule.get("status", DEFAULT_STATUSES[operation])
        delay = rule.get("delaySeconds", 0)
        entry = {
            "operation": operation,
            "playerId": player_id,
            "method": request.method,
            "path": request.path,
            "status": status,
        }
        calls.append(entry)
        events.append(dict(entry))
    if delay:
        time.sleep(delay)
    if status == 204:
        return "", 204
    if status >= 400:
        return jsonify({"error": "simulated_dependency_error"}), status
    return jsonify({"status": "ok", "playerId": player_id}), status


@app.post("/internal/players/<player_id>/collection/initialize")
def initialize(player_id):
    return reply("initialize", player_id)


@app.delete("/internal/players/<player_id>/collection")
def delete_collection(player_id):
    return reply("collector_delete", player_id)


@app.delete("/internal/players/<player_id>/encounters")
def delete_encounters(player_id):
    return reply("encounter_delete", player_id)


@app.delete("/internal/players/<player_id>/battles")
def delete_battles(player_id):
    return reply("game_manager_delete", player_id)


@app.post("/introspect")
def introspect():
    with lock:
        status = rules.get("introspect", {}).get("status", 200)
    if status != 200:
        return jsonify(error="simulated_dependency_error"), status
    token = request.form.get("token")
    if token == "component-auth-unavailable":
        return jsonify(error="simulated_dependency_error"), 503
    if token == "component-player-token":
        return jsonify(active=True, sub="test-player-123", roles=["player"]), 200
    if token == "component-wrong-role":
        return jsonify(active=True, sub="test-player-123", roles=["observer"]), 200
    return jsonify(active=False), 200


@app.get("/internal/credentials/<player_id>")
def account_state(player_id):
    with lock:
        state = accounts.get(player_id)
    if state is None:
        return jsonify(error="not_found"), 404
    return jsonify(account_status=state), 200


@app.post("/internal/credentials/<player_id>/<operation>")
def change_account_state(player_id, operation):
    transitions = {
        "activate": ("pending", "active"),
        "begin-deletion": ("active", "deleting"),
        "begin-rollback": ("pending", "rolling_back"),
    }
    if operation not in transitions:
        return jsonify(error="not_found"), 404
    with lock:
        state = accounts.get(player_id)
        status = rules.get(operation, {}).get("status", 204)
        if state is None:
            status = 404
        elif state not in transitions[operation]:
            status = 409
        elif status == 204:
            accounts[player_id] = transitions[operation][1]
        entry = {"operation": operation, "playerId": player_id, "status": status}
        identity_calls.append(entry)
        events.append(dict(entry))
    if status == 204:
        return "", 204
    return jsonify(error="simulated_dependency_error"), status


@app.delete("/internal/credentials/<player_id>")
def delete_identity(player_id):
    with lock:
        state = accounts.get(player_id)
        status = rules.get("remove_identity", {}).get("status", 204)
        if state is not None and state not in ("deleting", "rolling_back"):
            status = 409
        elif status == 204:
            accounts.pop(player_id, None)
        entry = {"operation": "remove_identity", "playerId": player_id, "status": status}
        identity_calls.append(entry)
        events.append(dict(entry))
    if status == 204:
        return "", 204
    return jsonify(error="simulated_dependency_error"), status


# Ripristina lo stato dello stub, opzionalmente anche gli account.
def reset_state(*, restore_accounts=False):
    with lock:
        calls.clear()
        identity_calls.clear()
        events.clear()
        rules.clear()
        if restore_accounts:
            accounts.clear()
            accounts.update(INITIAL_ACCOUNTS)


@app.post("/__reset")
def reset():
    reset_state()
    return jsonify({"status": "ok", "count": 0}), 200


@app.post("/__reset_all")
def reset_all():
    reset_state(restore_accounts=True)
    return jsonify({"status": "ok", "count": 0}), 200


@app.post("/__configure")
def configure():
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return jsonify({"error": "invalid_configuration"}), 400
    operation = body.get("operation")
    status = body.get("status", DEFAULT_STATUSES.get(operation))
    delay = body.get("delaySeconds", 0)
    if (
        operation not in DEFAULT_STATUSES
        or type(status) is not int
        or not 200 <= status <= 599
        or type(delay) not in (int, float)
        or not 0 <= delay <= 10
    ):
        return jsonify({"error": "invalid_configuration"}), 400
    with lock:
        rules[operation] = {"status": status, "delaySeconds": delay}
    return jsonify({"status": "ok", "operation": operation, "responseStatus": status}), 200


@app.get("/__calls")
def received():
    with lock:
        snapshot = [dict(entry) for entry in calls]
        identity_snapshot = [dict(entry) for entry in identity_calls]
        event_snapshot = [dict(entry) for entry in events]
    counts = Counter(call["operation"] for call in snapshot)
    latest = snapshot[-1] if snapshot else {}
    return jsonify({
        "calls": snapshot,
        "identityCalls": identity_snapshot,
        "events": event_snapshot,
        "count": len(snapshot),
        "initializeCount": counts["initialize"],
        "collectorDeleteCount": counts["collector_delete"],
        "encounterDeleteCount": counts["encounter_delete"],
        "gameManagerDeleteCount": counts["game_manager_delete"],
        "lastOperation": latest.get("operation"),
        "lastMethod": latest.get("method"),
        "lastPath": latest.get("path"),
    }), 200


@app.get("/health")
def health():
    return jsonify({"status": "ok", "service": "player-manager-dependencies-stub"}), 200


if __name__ == "__main__":
    app.run(
        host="0.0.0.0",
        port=5005,
        threaded=True,
        ssl_context=("/run/secrets/cert", "/run/secrets/key"),
    )
