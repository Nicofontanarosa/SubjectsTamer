"""Autenticazione delle richieste tra servizi, con un secret per ogni comunicazione diretta."""

import hmac
import os
from pathlib import Path

import requests
from flask import jsonify, request

from .authorization_policy import (
    SERVICE_POLICY,
    has_player_role,
    owns_resource,
    service_access_allowed,
)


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
        rule = SERVICE_POLICY[target].get(caller)
        is_test = caller == "test" and os.getenv("SERVICE_AUTH_TEST_MODE") == "1"
        if not rule and not is_test:
            return jsonify(error="unauthorized", message="Service authentication required"), 401
        expected = _secret(caller, target)
        supplied = request.headers.get("X-Service-Token", "")
        if not expected or not hmac.compare_digest(supplied.encode(), expected.encode()):
            return jsonify(error="unauthorized", message="Service authentication required"), 401
        if not is_test and not service_access_allowed(rule, request.path, request.method):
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
    if not has_player_role(roles) or not owns_resource(
        request.path, request.method, pid,
        query_ids=lambda: request.args.getlist("playerId"),
        json_body=lambda: request.get_json(silent=True),
    ):
        return jsonify(error="forbidden", message="Access denied"), 403
    return None
