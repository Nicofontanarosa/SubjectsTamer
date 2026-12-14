"""Composition of account registration and authentication requests."""

import re

import requests
from flask import Response, jsonify, request

from common.service_auth import headers as service_headers

from .config import AUTHENTICATOR_URL, PLAYER_MANAGER_URL, CA_BUNDLE
from .http import json_error


def account_call(target, method, path, body=None, token=None, timeout=8):
    url = AUTHENTICATOR_URL if target == "authenticator" else PLAYER_MANAGER_URL
    outgoing = service_headers("gateway", target)
    if token:
        outgoing["Authorization"] = "Bearer " + token
    return requests.request(
        method, url + path, json=body, headers=outgoing,
        timeout=timeout, verify=CA_BUNDLE, allow_redirects=False,
    )

def account_response(response):
    headers = (
        {"WWW-Authenticate": response.headers.get("WWW-Authenticate", "Bearer")}
        if response.status_code == 401
        else {}
    )
    return Response(
        response.content, status=response.status_code,
        content_type=response.headers.get("Content-Type", "application/json"),
        headers=headers,
    )

def account_entry(path):
    # Il gateway separa i dati di accesso dal profilo; la saga applicativa è nel Player Manager.
    if path == "token" and request.mimetype == "application/x-www-form-urlencoded":
        if any(len(request.form.getlist(key)) != 1 for key in request.form):
            return json_error("invalid_request", "Duplicate form fields are not allowed", 400)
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
        if (
            not isinstance(player_id, str)
            or not re.fullmatch(r"[A-Za-z0-9_-]{1,128}", player_id)
            or not isinstance(token, str)
            or not token
        ):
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
        return jsonify({
            "player": player,
            **{key: identity[key] for key in ("access_token", "token_type", "expires_in")},
        }), 201 if path == "players" else 200
    except requests.Timeout:
        return json_error("upstream_timeout", "The requested service timed out", 504)
    except (requests.RequestException, ValueError, KeyError, TypeError):
        return json_error("upstream_unavailable", "Account service unavailable", 502)
