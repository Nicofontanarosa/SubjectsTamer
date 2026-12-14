"""Request authentication, authorization and rate-limit enforcement."""

import re
import sqlite3

import requests
from flask import current_app, g, jsonify, request

from common.authorization_policy import has_player_role, owns_resource
from common.service_auth import headers as service_headers

from .config import AUTHENTICATOR_URL, CA_BUNDLE, LOGIN_LIMIT, REGISTRATION_LIMIT
from .http import json_error
from .rate_limit import consume_attempt
from .routing import target_for


# Centralized authentication, deny by default for all routed API operations.
def unauthorized():
    response = jsonify(error="unauthorized", message="Missing, invalid or expired session")
    response.headers["WWW-Authenticate"] = "Bearer"
    return response, 401

def authenticate_request():
    method = request.method
    path = request.path.strip("/")
    if method == "OPTIONS" or (method == "GET" and path in ("", "health")):
        return None
    if any(part in (".", "..") for part in path.split("/")) or target_for(path, method) is None:
        return json_error("not_found", "API route not found", 404)
    if request.content_length is not None and request.content_length > current_app.config["MAX_CONTENT_LENGTH"]:
        return json_error("request_too_large", "Request body is too large", 413)
    if method == "POST" and path in ("players", "auth/login", "token"):
        operation = "registration" if path == "players" else "login"
        limit = REGISTRATION_LIMIT if operation == "registration" else LOGIN_LIMIT
        try:
            retry_after = consume_attempt(request.remote_addr or "unknown", operation, limit)
        except sqlite3.Error:
            current_app.logger.exception("Rate limit storage unavailable")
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
        upstream = requests.post(
            AUTHENTICATOR_URL + "/introspect",
            data={
                "token": token,
                "operation": (
                    "delete_account"
                    if method == "DELETE" and re.fullmatch(r"players/[^/]+", path)
                    else "access"
                ),
            },
            headers=service_headers("gateway", "authenticator"),
            timeout=5,
            verify=CA_BUNDLE,
            allow_redirects=False,
        )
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
    if not has_player_role(roles):
        return json_error("forbidden", "Access denied", 403)
    g.player_id = pid
    g.player_email = info.get("email")
    # Apply the same ownership policy as the receiving microservice.
    if not owns_resource(
        "/" + path, method, pid,
        query_ids=lambda: request.args.getlist("playerId"),
        json_body=lambda: request.get_json(silent=True),
    ):
        return json_error("forbidden", "Access denied", 403)
    return None
