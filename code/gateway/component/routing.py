"""Route resolution and forwarding to backend services."""

import re
import uuid

import requests
from flask import Response, current_app, g, jsonify, request

from common.service_auth import headers as service_headers

from .config import (
    AUTHENTICATOR_URL, PLAYER_MANAGER_URL, COLLECTOR_URL,
    GAME_MANAGER_URL, ENCOUNTER_URL, REQUEST_TIMEOUT, CA_BUNDLE,
)
from .http import json_error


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

def forward_request(public_path):
    target_url = target_for(public_path, request.method)
    if target_url is None:
        return json_error("not_found", "API route not found", 404)

    headers = {
        key: value
        for key, value in request.headers
        if key.lower() in ("content-type", "accept")
    }
    target = {
        AUTHENTICATOR_URL: "authenticator",
        PLAYER_MANAGER_URL: "player_manager",
        COLLECTOR_URL: "collector",
        GAME_MANAGER_URL: "game_manager",
        ENCOUNTER_URL: "encounter",
    }[target_url]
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
        current_app.logger.exception("Could not reach API service for %s", public_path)
        return json_error("upstream_unavailable", "The requested service is unavailable", 502)

    if (
        target == "player_manager"
        and request.method in ("GET", "PUT")
        and public_path.startswith("players/")
        and upstream.status_code == 200
    ):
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
        headers={
            "X-Request-ID": str(uuid.uuid4()),
            **(
                {"WWW-Authenticate": upstream.headers.get("WWW-Authenticate", "Bearer")}
                if upstream.status_code == 401
                else {}
            ),
            **({"Cache-Control": "no-store"} if target == "authenticator" else {}),
        },
    )
