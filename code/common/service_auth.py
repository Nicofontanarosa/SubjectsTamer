"""Autenticazione delle richieste tra servizi, con un secret per ogni comunicazione diretta."""

import hmac
import os
import re
from pathlib import Path

import requests
from flask import jsonify, request

# soltanto i chiamanti elencati possono accedere ai percorsi associati.
# il Gateway non inoltra gli header di servizio ricevuti dal frontend.
POLICY = {
    "authenticator": {
        "gateway": r"/(?:internal/credentials|auth/(?:login|logout)|token|introspect)",
        "player_manager": r"/(?:introspect|internal/credentials/[^/]+(?:/(?:activate|begin-deletion|begin-rollback))?)",
        "collector": r"/introspect",
        "encounter": r"/introspect",
        "game_manager": r"/introspect",
    },
    "player_manager": {
        "gateway": r"/(?:players/[^/]+|tutorial|internal/(?:registration|players/[^/]+))",
    },
    "collector": {
        "gateway": r"/(?:monsters(?:/[^/]+/image)?|players/[^/]+/(?:collection|team))",
        "player_manager": r"/internal/players/[^/]+/collection(?:/initialize)?",
        "game_manager": r"/internal/players/[^/]+/(?:team|collection/monsters(?:/[^/]+)?)",
    },
    "encounter": {
        "gateway": r"/players/[^/]+/encounters",
        "player_manager": r"/internal/players/[^/]+/encounters",
        "game_manager": r"/internal/(?:encounters|players/[^/]+/encounters/[^/]+)",
    },
    "game_manager": {
        "gateway": r"/battles(?:/[^/]+/actions)?",
        "player_manager": r"/internal/players/[^/]+/battles",
    },
}


def _secret(caller, target):
    # il secret noto è valido soltanto nei compose dedicati ai component test.
    if os.getenv("SERVICE_AUTH_TEST_MODE") == "1":
        return "component-test-only"
    try:
        secret_dir = Path(os.getenv("SERVICE_SECRET_DIR", "/run/secrets"))
        value = (secret_dir / f"svc_{caller}_{target}").read_text().strip()
    except OSError:
        return ""
    return value


def headers(caller, target):
    token = _secret(caller, target)
    if not token:
        # in assenza del secret, il destinatario rifiuta la richiesta.
        return {}
    return {"X-Service-Caller": caller, "X-Service-Token": token}


def protect(app, target):
    @app.before_request
    def authenticate_service():
        if request.path == "/health" and request.method == "GET":
            return None
        caller = request.headers.get("X-Service-Caller", "")
        pattern = POLICY[target].get(caller)
        is_test = caller == "test" and os.getenv("SERVICE_AUTH_TEST_MODE") == "1"
        if not pattern and not is_test:
            return jsonify(error="unauthorized", message="Service authentication required"), 401
        expected = _secret(caller, target)
        supplied = request.headers.get("X-Service-Token", "")
        if not expected or not hmac.compare_digest(supplied.encode(), expected.encode()):
            return jsonify(error="unauthorized", message="Service authentication required"), 401
        if not is_test and (
            not re.fullmatch(pattern, request.path)
            or not allowed_method(target, caller, request.path, request.method)
        ):
            return jsonify(error="forbidden", message="Service access denied"), 403
        # Le richieste pubbliche devono essere autorizzate anche vicino ai dati.
        # Le chiamate di servizio interne hanno una policy distinta e non usano il JWT.
        if caller == "gateway" and target != "authenticator" and request.path != "/internal/registration":
            return authorize_user(target)
        return None


def authorize_user(target):
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme.lower() != "bearer" or not token or len(token) > 8192:
        return jsonify(error="unauthorized", message="Missing or invalid session"), 401
    operation = "delete_account" if target == "player_manager" and request.method == "DELETE" else "access"
    try:
        response = requests.post(
            os.environ.get("AUTHENTICATOR_URL", "https://authenticator:5005").rstrip("/") + "/introspect",
            data={"token": token, "operation": operation}, headers=headers(target, "authenticator"),
            timeout=3, verify=os.environ.get("CA_BUNDLE", "/run/secrets/ca"), allow_redirects=False,
        )
        if response.status_code != 200:
            raise ValueError()
        identity = response.json()
        if not isinstance(identity, dict) or type(identity.get("active")) is not bool:
            raise ValueError()
        if not identity["active"]:
            return jsonify(error="unauthorized", message="Missing or invalid session"), 401
        pid, roles = identity.get("sub"), identity.get("roles")
        if not isinstance(pid, str) or not pid or not isinstance(roles, list):
            raise ValueError()
    except (requests.RequestException, ValueError):
        return jsonify(error="auth_unavailable", message="Session verification unavailable"), 503
    match = re.fullmatch(r"/(?:internal/)?players/([^/]+)(?:/(?:collection|team|encounters))?", request.path)
    if "player" not in roles or (match and match.group(1) != pid):
        return jsonify(error="forbidden", message="Access denied"), 403
    if target == "collector" and request.path == "/monsters":
        ids = request.args.getlist("playerId")
        if ids and ids != [pid]:
            return jsonify(error="forbidden", message="Access denied"), 403
    if target == "game_manager":
        body = request.get_json(silent=True)
        if isinstance(body, dict) and isinstance(body.get("playerId"), str) and body["playerId"] and body["playerId"] != pid:
            return jsonify(error="forbidden", message="Access denied"), 403
    return None


def allowed_method(target, caller, path, method):
    if target == "authenticator":
        if path == "/introspect":
            return method == "POST"
        if caller == "gateway":
            return method == "POST"
        if caller == "player_manager":
            if path.endswith(("/activate", "/begin-deletion", "/begin-rollback")):
                return method == "POST"
            return method in ("GET", "DELETE")
        return False
    if caller == "gateway":
        if target == "player_manager":
            if path == "/internal/registration":
                return method == "POST"
            if path.startswith("/internal/players/"):
                return method == "DELETE"
            return method in ("GET", "PUT") if path.startswith("/players/") else method == "GET"
        if target == "collector":
            return method == ("PUT" if path.endswith("/team") else "GET")
        return method == ("POST" if target == "game_manager" else "GET")
    if caller == "player_manager":
        return method == ("POST" if path.endswith("/initialize") else "DELETE")
    if caller == "game_manager":
        if path.endswith("/team"):
            return method == "GET"
        return method == ("POST" if path.endswith("/monsters") or path == "/internal/encounters" else "DELETE")
    return False
