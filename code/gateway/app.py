import logging
import os
import re
import sqlite3
import time
import uuid
from contextlib import closing

import requests
from flask import Flask, Response, jsonify, make_response, request, g
from werkzeug.exceptions import RequestEntityTooLarge

from common.service_auth import headers as service_headers

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 16384
# Local SQLite counters are shared by both Gunicorn workers, not stored per process.
RATE_LIMIT_DB = os.getenv("RATE_LIMIT_DB", "/tmp/gateway-rate-limit.sqlite")
RATE_WINDOW = 60
LOGIN_LIMIT = int(os.getenv("LOGIN_RATE_LIMIT", "60"))
REGISTRATION_LIMIT = int(os.getenv("REGISTRATION_RATE_LIMIT", "20"))
if LOGIN_LIMIT < 1 or REGISTRATION_LIMIT < 1:
    raise ValueError("Rate limits must be positive")
AUTHENTICATOR_URL = os.environ.get("AUTHENTICATOR_URL", "https://authenticator:5005").rstrip("/")
app.logger.setLevel(logging.INFO)
PLAYER_MANAGER_URL = os.environ.get("PLAYER_MANAGER_URL", "https://player-manager:5005").rstrip("/")
COLLECTOR_URL = os.environ.get("COLLECTOR_URL", "https://collector:5005").rstrip("/")
GAME_MANAGER_URL = os.environ.get("GAME_MANAGER_URL", "https://game-manager:5005").rstrip("/")
ENCOUNTER_URL = os.environ.get("ENCOUNTER_URL", "https://encounter:5005").rstrip("/")
REQUEST_TIMEOUT = 8
CA_BUNDLE = os.environ.get("CA_BUNDLE", "/run/secrets/ca")
CORS_ORIGINS = {
    origin.strip()
    for origin in os.environ.get(
        "CORS_ORIGINS", "https://localhost:8000,https://127.0.0.1:8000"
    ).split(",")
    if origin.strip()
}

# Returns a JSON error response with the specified code, message, and status.
def json_error(code, message, status):
    return jsonify({"error": code, "message": message}), status

@app.errorhandler(RequestEntityTooLarge)
def handle_large_request(error):
    return json_error("request_too_large", "Request body is too large", 413)


def consume_attempt(client, operation, limit):
    # Use the actual peer address, not client-controlled X-Forwarded-For.
    # The window is fixed; a rejected request never extends it.
    now = int(time.time())
    window_end = (now // RATE_WINDOW + 1) * RATE_WINDOW
    with closing(sqlite3.connect(RATE_LIMIT_DB, timeout=3)) as db, db:
        db.execute("BEGIN IMMEDIATE")
        db.execute("""CREATE TABLE IF NOT EXISTS attempts (
            client TEXT NOT NULL, operation TEXT NOT NULL,
            expires_at INTEGER NOT NULL, count INTEGER NOT NULL,
            PRIMARY KEY(client, operation)
        )""")
        db.execute("DELETE FROM attempts WHERE expires_at <= ?", (now,))
        row = db.execute(
            "SELECT count FROM attempts WHERE client = ? AND operation = ?",
            (client, operation),
        ).fetchone()
        if row is not None and row[0] >= limit:
            return window_end - now
        db.execute("""INSERT INTO attempts VALUES (?, ?, ?, 1)
            ON CONFLICT(client, operation) DO UPDATE SET count = count + 1""",
            (client, operation, window_end),
        )
    return 0


# Determines the target service URL based on the request path and method.
def target_for(path, method):
    if path == "players" and method == "POST":
        return AUTHENTICATOR_URL
    if path in ("auth/login", "auth/logout", "token") and method == "POST":
        return AUTHENTICATOR_URL
    if path == "tutorial" and method == "GET":
        return PLAYER_MANAGER_URL
    if path == "monsters" and method == "GET":
        return COLLECTOR_URL
    if re.fullmatch(r"monsters/[^/]+/image", path) and method == "GET":
        return COLLECTOR_URL
    if path == "battles" and method == "POST":
        return GAME_MANAGER_URL
    if re.fullmatch(r"battles/[^/]+/actions", path) and method == "POST":
        return GAME_MANAGER_URL

    player_match = re.fullmatch(r"players/([^/]+)", path)
    if player_match and method == "DELETE":
        return PLAYER_MANAGER_URL
    if player_match and method in ("GET", "PUT"):
        return PLAYER_MANAGER_URL
    if re.fullmatch(r"players/[^/]+/collection", path) and method == "GET":
        return COLLECTOR_URL
    if re.fullmatch(r"players/[^/]+/team", path) and method == "PUT":
        return COLLECTOR_URL
    if re.fullmatch(r"players/[^/]+/encounters", path) and method == "GET":
        return ENCOUNTER_URL
    if path.startswith("internal/"):
        return None
    return None

# Adds CORS headers to the response if the request's origin is allowed.
@app.after_request
def add_cors_headers(response):
    origin = request.headers.get("Origin")
    if origin in CORS_ORIGINS:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.vary.add("Origin")
        response.headers["Access-Control-Allow-Headers"] = "Content-Type, Authorization"
        response.headers["Access-Control-Expose-Headers"] = "Retry-After"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, PUT, PATCH, DELETE, OPTIONS"
        response.headers["Access-Control-Max-Age"] = "600"
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["Referrer-Policy"] = "no-referrer"
    response.headers["Content-Security-Policy"] = "default-src 'none'; frame-ancestors 'none'"
    response.headers["Cache-Control"] = "no-store"
    return response

# Centralized authentication, deny by default for all routed API operations.
def unauthorized():
    response = jsonify(error="unauthorized", message="Missing, invalid or expired session")
    response.headers["WWW-Authenticate"] = "Bearer"
    return response, 401


@app.before_request
def authenticate_request():
    method = request.method
    path = request.path.strip("/")
    if method == "OPTIONS" or (method == "GET" and path in ("", "health")):
        return None
    if any(part in (".", "..") for part in path.split("/")) or target_for(path, method) is None:
        return json_error("not_found", "API route not found", 404)
    if request.content_length is not None and request.content_length > app.config["MAX_CONTENT_LENGTH"]:
        return json_error("request_too_large", "Request body is too large", 413)
    if method == "POST" and path in ("players", "auth/login", "token"):
        operation = "registration" if path == "players" else "login"
        limit = REGISTRATION_LIMIT if operation == "registration" else LOGIN_LIMIT
        try:
            retry_after = consume_attempt(request.remote_addr or "unknown", operation, limit)
        except sqlite3.Error:
            app.logger.exception("Rate limit storage unavailable")
            return json_error("auth_unavailable", "Authentication temporarily unavailable", 503)
        if retry_after:
            response = jsonify(error="rate_limited", message="Too many attempts. Try again shortly.")
            response.headers["Retry-After"] = str(retry_after)
            return response, 429
        return None
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token or len(token) > 8192:
        return unauthorized()
    try:
        upstream = requests.post(AUTHENTICATOR_URL + "/introspect", data={"token": token, "operation": "delete_account" if method == "DELETE" and re.fullmatch(r"players/[^/]+", path) else "access"},
                                 headers=service_headers("gateway", "authenticator"),
                                 timeout=5, verify=CA_BUNDLE, allow_redirects=False)
        if upstream.status_code != 200:
            return json_error("auth_unavailable", "Session verification unavailable", 503)
        info = upstream.json()
        if not isinstance(info, dict) or type(info.get("active")) is not bool:
            raise ValueError("Invalid introspection response")
    except (requests.RequestException, ValueError):
        return json_error("auth_unavailable", "Session verification unavailable", 503)
    if not info["active"]:
        return unauthorized()
    pid = info.get("sub")
    roles = info.get("roles")
    if not isinstance(pid, str) or not pid or not isinstance(roles, list):
        return json_error("auth_unavailable", "Session verification unavailable", 503)
    if "player" not in roles:
        return json_error("forbidden", "Access denied", 403)
    g.player_id = pid
    g.player_email = info.get("email")
    # The route, query parameter and battle JSON must identify the authenticated player.
    match = re.fullmatch(r"players/([^/]+)(?:/(?:collection|team|encounters))?", path)
    if match and match.group(1) != pid:
        return json_error("forbidden", "Access denied", 403)
    if path == "monsters":
        ids = request.args.getlist("playerId")
        if ids and (len(ids) != 1 or ids[0] != pid):
            return json_error("forbidden", "Access denied", 403)
    if method == "POST" and (path == "battles" or re.fullmatch(r"battles/[^/]+/actions", path)):
        data = request.get_json(silent=True)
        # Let the game manager retain its normal 400 validation for malformed/missing IDs.
        if isinstance(data, dict) and isinstance(data.get("playerId"), str) and data["playerId"] and data["playerId"] != pid:
            return json_error("forbidden", "Access denied", 403)
    return None


def account_call(target, method, path, body=None, token=None, timeout=8):
    url = AUTHENTICATOR_URL if target == "authenticator" else PLAYER_MANAGER_URL
    outgoing = service_headers("gateway", target)
    if token:
        outgoing["Authorization"] = "Bearer " + token
    return requests.request(method, url + path, json=body, headers=outgoing,
                            timeout=timeout, verify=CA_BUNDLE, allow_redirects=False)


def account_response(response):
    headers = {"WWW-Authenticate": response.headers.get("WWW-Authenticate", "Bearer")} if response.status_code == 401 else {}
    return Response(response.content, status=response.status_code,
                    content_type=response.headers.get("Content-Type", "application/json"), headers=headers)


def account_entry(path):
    # Il gateway separa i dati di accesso dal profilo; la saga applicativa è nel Player Manager.
    if path == "token" and request.mimetype == "application/x-www-form-urlencoded":
        body = request.form.to_dict()
    else:
        body = request.get_json(silent=True)
    if not isinstance(body, dict):
        return json_error("invalid_request", "A JSON object is required", 400)
    if body.get("grant_type", "password") != "password":
        return json_error("unsupported_grant_type", "Only password grant is supported", 400)
    credentials = {"email": body.get("email", body.get("username")), "password": body.get("password")}
    try:
        reserved_id = None
        if path == "players":
            reserved = account_call("authenticator", "POST", "/internal/credentials", credentials)
            if reserved.status_code not in (200, 201):
                return account_response(reserved)
            player_id = reserved_id = reserved.json()["playerId"]
            if not isinstance(player_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", player_id):
                raise ValueError()
            profile = {key: body[key] for key in ("nickname", "avatar", "bio") if key in body}
            profile["playerId"] = player_id
            registered = account_call("player_manager", "POST", "/internal/registration", profile, timeout=25)
            if registered.status_code not in (200, 201):
                return account_response(registered)
            if registered.json()["player"]["playerId"] != player_id:
                raise ValueError()
        logged = account_call("authenticator", "POST", "/token" if path == "token" else "/auth/login", credentials)
        if logged.status_code != 200:
            return account_response(logged)
        identity = logged.json()
        player_id, token = identity["playerId"], identity["access_token"]
        if reserved_id is not None and player_id != reserved_id:
            raise ValueError()
        if not isinstance(player_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", player_id) or not isinstance(token, str) or not token:
            raise ValueError()
        # il password grant non ha bisogno del profilo; login e registrazione preservano il contratto del frontend.
        if path == "token":
            return account_response(logged)
        try:
            response = account_call("player_manager", "GET", "/players/" + player_id, token=token)
            if response.status_code != 200:
                raise ValueError()
            player = response.json()["player"]
            if player["playerId"] != player_id:
                raise ValueError()
        except (requests.RequestException, ValueError, KeyError, TypeError):
            # Non consegniamo un token se non possiamo restituire il profilo richiesto.
            # Revoca best effort; in caso di guasto il token non consegnato scade comunque.
            try:
                account_call("authenticator", "POST", "/auth/logout", token=token)
            except requests.RequestException:
                pass
            return json_error("upstream_unavailable", "Player profile unavailable", 503)
        player["email"] = identity["email"]
        return jsonify({"player": player, **{key: identity[key] for key in ("access_token", "token_type", "expires_in")}}), 201 if path == "players" else 200
    except requests.Timeout:
        return json_error("upstream_timeout", "The requested service timed out", 504)
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return json_error("upstream_unavailable", "Account service unavailable", 502)


# Dispatches incoming requests to the appropriate backend service based on the request path and method.
@app.route("/<path:public_path>", methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"])
def dispatch(public_path):
    if request.method == "OPTIONS":
        return make_response("", 204)
    if request.method == "POST" and public_path in ("players", "auth/login", "token"):
        return account_entry(public_path)
    target_url = target_for(public_path, request.method)
    if target_url is None:
        return json_error("not_found", "API route not found", 404)

    headers = {
        key: value
        for key, value in request.headers
        if key.lower() in ("content-type", "accept")
    }
    target = {AUTHENTICATOR_URL: "authenticator", PLAYER_MANAGER_URL: "player_manager",
              COLLECTOR_URL: "collector", GAME_MANAGER_URL: "game_manager", ENCOUNTER_URL: "encounter"}[target_url]
    headers.update(service_headers("gateway", target))
    if hasattr(g, "player_id"):
        headers["Authorization"] = request.headers["Authorization"]
    path = "internal/" + public_path if target == "player_manager" and request.method == "DELETE" else public_path
    upstream_url = f"{target_url}/{path}"
    try:
        upstream = requests.request(
            request.method,
            upstream_url,
            params=request.args,
            data=request.get_data() if request.method not in ("GET", "HEAD") else None,
            headers=headers,
            timeout=40 if target == "player_manager" and request.method == "DELETE" else REQUEST_TIMEOUT,
            verify=CA_BUNDLE,
            allow_redirects=False,
        )
    except requests.Timeout:
        return json_error("upstream_timeout", "The requested service timed out", 504)
    except requests.RequestException:
        app.logger.exception("Could not reach API service for %s", public_path)
        return json_error("upstream_unavailable", "The requested service is unavailable", 502)

    if target == "player_manager" and request.method in ("GET", "PUT") and public_path.startswith("players/") and upstream.status_code == 200:
        try:
            result = upstream.json()
            if result["player"]["playerId"] != g.player_id:
                raise ValueError()
            result["player"]["email"] = g.player_email
            return jsonify(result), 200
        except (ValueError, KeyError, TypeError):
            return json_error("upstream_error", "Invalid profile response", 502)
    content_type = upstream.headers.get("Content-Type", "application/json")
    return Response(
        upstream.content,
        status=upstream.status_code,
        content_type=content_type,
        headers={"X-Request-ID": str(uuid.uuid4()), **({"WWW-Authenticate": upstream.headers.get("WWW-Authenticate", "Bearer")} if upstream.status_code == 401 else {}), **({"Cache-Control": "no-store"} if target == "authenticator" else {})},
    )

# Health check endpoint to verify the API gateway is operational.
@app.get("/health")
def health():
    return jsonify({"status": "ok", "service": "api-gateway"}), 200

# Root endpoint providing basic service information.
@app.get("/")
def root():
    return jsonify({"service": "monster-tamer-api", "health": "/health"}), 200


@app.cli.command("create-user")
def create_user():
    """Provision a complete player via the same registration flow (password prompt)."""
    import click
    email = click.prompt("Email")
    nickname = click.prompt("Nickname")
    password = click.prompt("Password", hide_input=True, confirmation_prompt=True)
    with app.test_request_context("/players", method="POST", json={"email": email, "nickname": nickname, "password": password}):
        response = app.make_response(account_entry("players"))
        if response.status_code != 201:
            raise click.ClickException("Registration did not complete; retry or inspect service logs")
        result = response.get_json()
        try:
            account_call("authenticator", "POST", "/auth/logout", token=result["access_token"])
        except requests.RequestException:
            pass
        click.echo("Created player " + result["player"]["playerId"])
